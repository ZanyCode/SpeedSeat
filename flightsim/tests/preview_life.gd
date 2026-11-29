extends Node3D
## Life / easter-egg preview: builds the world + the Life module and frames every egg
## (and a few hero shots) from a low pass, saving one PNG per view.
##
## godot --path flightsim --rendering-driver opengl3 res://tests/preview_life.tscn -- \
##     --out=/some/dir [--views=shipwreck,duck] [--frames=20] [--hour=16.5] [--dist=220] [--alt=70]
##     [--measure]   also print what the Life module costs per view (draw calls / primitives
##                   with and without it, CPU time of its _process)
## A dummy "Aircraft" node follows the camera so people wave and eggs get discovered
## (discoveries go to user://preview_life.cfg, not the real settings).

const MODULES := [
	["Environment", "res://scripts/world/environment_builder.gd"],
	["Island", "res://scripts/world/island.gd"],
	["Water", "res://scripts/world/water.gd"],
	["Airport", "res://scripts/world/airport.gd"],
	["Vegetation", "res://scripts/world/vegetation.gd"],
	["Life", "res://scripts/world/life/life.gd"],
]

var _cam: Camera3D
var _plane: Node3D
var _out := "user://preview_life"
var _frames := 20
var _views := {}
var _order: Array = []
var _measure := false


func _ready() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else ""
	_plane = Node3D.new()
	_plane.name = "Aircraft"
	add_child(_plane)
	for m in MODULES:
		if not ResourceLoader.exists(m[1]):
			continue
		var t1 := Time.get_ticks_msec()
		var script: Script = load(m[1])
		if script == null or not script.can_instantiate():
			push_warning("PREVIEW module failed: " + m[0])
			continue
		var node: Node = script.new()
		node.name = m[0]
		if m[0] == "Life":
			node.discovery.path = "user://preview_life.cfg"
			var cfg := ConfigFile.new()
			cfg.save("user://preview_life.cfg")
		add_child(node)
		print("PREVIEW module %s: %d ms" % [m[0], Time.get_ticks_msec() - t1])
	_cam = Camera3D.new()
	_cam.far = 30000.0
	_cam.near = 0.3
	_cam.fov = 60.0
	add_child(_cam)
	_cam.make_current()
	_out = args.get("out", _out)
	_frames = int(args.get("frames", "20"))
	_measure = args.has("measure")
	var dist := float(args.get("dist", "220"))
	var alt := float(args.get("alt", "70"))
	_make_views(dist, alt)
	_order = (args["views"] as String).split(",") if args.has("views") else _views.keys()
	DirAccess.make_dir_recursive_absolute(_out)
	_run.call_deferred()


func _make_views(dist: float, alt: float) -> void:
	var s := LifeLayout.sites()
	for e in LifeLayout.eggs():
		var site: Dictionary = s[e[3]]
		var p: Vector3 = LifeLayout.egg_position(e)
		var d: Vector2 = site.get("dir", Vector2(0, 1))
		var look := p
		var from_dir := Vector2(d.x, d.y).rotated(0.6)  # obliquely from the sea side by default
		var dd := dist
		var aa := alt
		match e[0]:
			"speedseat":
				from_dir = Vector2(0.15, 1.0).normalized()
				dd = 520.0
				aa = 120.0
			"falls":
				dd = 120.0
				aa = 30.0
			"ufo":
				from_dir = Vector2(0.85, 0.5).normalized()
				dd = 240.0
				aa = 12.0
			"bottle":
				dd = 60.0
				aa = 22.0
			"lighthouse":
				dd = 180.0
				aa = 45.0
			"electra":
				dd = 120.0
				aa = 45.0
		var cam := Vector3(p.x + from_dir.x * dd, maxf(p.y, 0.0) + aa, p.z + from_dir.y * dd)
		cam.y = maxf(cam.y, Island.grid_height(cam.x, cam.z) + 15.0)
		_views[e[0]] = [cam, look]
	var beach: Dictionary = s["beach"]
	var bp: Vector3 = beach["pos"]
	var bd: Vector2 = beach["dir"]
	_views["hero_beach"] = [bp + Vector3(bd.x * 90.0 + bd.y * 60.0, 28.0, bd.y * 90.0 - bd.x * 60.0), bp + Vector3(bd.x * 5.0, 0.0, bd.y * 5.0)]
	_views["hero_lagoon"] = [Vector3(700.0, 160.0, 1500.0), Vector3(400.0, 0.0, 700.0)]
	_views["hero_airport"] = [Vector3(140.0, 45.0, 330.0), Vector3(0.0, 4.0, 420.0)]
	_views["hero_volcano"] = [Vector3(450.0, 420.0, 600.0), Vector3(450.0, 300.0, -1000.0)]
	var w: Dictionary = s["whale"]
	_views["whale"] = [w["pos"] + Vector3(320.0, 60.0, 200.0), w["pos"]]
	var dl: Dictionary = s["dolphins"]
	_views["dolphins"] = [dl["pos"] + Vector3(110.0, 35.0, 60.0), dl["pos"]]
	_views["dusk_bar"] = _views["hero_beach"]


func _run() -> void:
	var life := get_node("Life")
	for v in _order:
		if not _views.has(v):
			print("PREVIEW unknown view ", v)
			continue
		var pv: Array = _views[v]
		_cam.look_at_from_position(pv[0], pv[1], Vector3.UP)
		_plane.global_position = pv[0]
		for i in _frames:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var path := "%s/%s.png" % [_out, v]
		img.save_png(path)
		var rs := RenderingServer
		if _measure:
			var dc := rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
			var pr := rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
			life.visible = false
			for i in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			print("PREVIEW life_cost view=%s draw_calls=%d primitives=%d cpu_us=%.0f" % [v,
				dc - rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
				pr - rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), life.process_usec])
			life.visible = true
		print("PREVIEW view=%s cam=%s draw_calls=%d objects=%d primitives=%d found=%d -> %s" % [v, str(pv[0].round()),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), life.discovery.count(), path])
	get_tree().quit()
