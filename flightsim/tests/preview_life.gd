extends Node3D
## Life / easter-egg preview: builds the world + the Life module and frames every egg
## (and a few hero shots) from a low pass, saving one PNG per view.
##
## godot --path flightsim --rendering-driver opengl3 res://tests/preview_life.tscn -- \
##     --out=/some/dir [--views=shipwreck,duck] [--frames=20] [--hour=16.5] [--dist=220] [--alt=70]
##     [--skip=Vegetation,Airport]  leave world modules out (faster model iteration)
##     [--fov=60] [--preset=high] [--env=ssao_enabled=false;glow_enabled=false] [--sun=shadow_enabled=false]
##     [--breakdown] with --measure: primitives per Life child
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
	["Village", "res://scripts/world/village.gd"],
	["Life", "res://scripts/world/life/life.gd"],
]

var _cam: Camera3D
var _plane: Node3D
var _out := "user://preview_life"
var _frames := 20
var _views := {}
var _order: Array = []
var _measure := false
var _breakdown := false
var _gallery_at := Vector3.ZERO
var _gallery_built := false


func _ready() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else ""
	_plane = Node3D.new()
	_plane.name = "Aircraft"
	add_child(_plane)
	var skip: PackedStringArray = (args.get("skip", "") as String).split(",")
	for m in MODULES:
		if m[0] in skip or not ResourceLoader.exists(m[1]):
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
	_cam.fov = float(args.get("fov", "60"))
	add_child(_cam)
	_cam.make_current()
	_out = args.get("out", _out)
	_frames = int(args.get("frames", "20"))
	_measure = args.has("measure")
	_breakdown = args.has("breakdown")
	var dist := float(args.get("dist", "220"))
	var alt := float(args.get("alt", "70"))
	_make_views(dist, alt)
	_order = (args["views"] as String).split(",") if args.has("views") else _views.keys()
	# --preset=low|medium|high|ultra applies the game's graphics preset (as main.gd does);
	# --env=prop=value;prop=value overrides Environment properties (lighting experiments).
	if args.has("preset"):
		GraphicsSettings.apply_preset(self, GraphicsSettings.preset_from_name(str(args["preset"])) as GraphicsSettings.Preset)
	if args.has("env"):
		for we in find_children("*", "WorldEnvironment", true, false):
			var env: Environment = (we as WorldEnvironment).environment
			for kv in (args["env"] as String).split(";"):
				var pv := kv.split("=")
				if pv.size() == 2 and env:
					env.set(pv[0], str_to_var(pv[1]))
	if args.has("sun"):
		for dl in find_children("*", "DirectionalLight3D", true, false):
			for kv in (args["sun"] as String).split(";"):
				var pv := kv.split("=")
				if pv.size() == 2:
					dl.set(pv[0], str_to_var(pv[1]))
	if not args.has("toast"):
		var life_node := get_node_or_null("Life")
		if life_node:
			for ch in life_node.get_children():
				if ch is CanvasLayer:
					ch.visible = false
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
	# Close-ups (model quality). Tracking views: [node path, local camera offset, local look offset].
	_views["cu_sailboat"] = ["Life/Sailboat_1", Vector3(16.0, 6.0, -12.0), Vector3(0, 4.0, 0)]
	_views["cu_sailboat2"] = ["Life/Sailboat_2", Vector3(-14.0, 9.0, 16.0), Vector3(0, 4.0, 0)]
	_views["cu_catamaran"] = ["Life/Catamaran", Vector3(-18.0, 8.0, -14.0), Vector3(0, 4.0, 0)]
	_views["cu_speedboat"] = ["Life/Speedboat", Vector3(14.0, 7.0, 4.0), Vector3(0, 0.5, 10.0)]
	_views["cu_fishing"] = ["Life/FishingBoat", Vector3(16.0, 8.0, -12.0), Vector3(0, 2.0, 0)]
	_views["cu_turtle"] = ["Life/Egg_Turtle", Vector3(26.0, 14.0, -22.0), Vector3(0, 0.0, -2.0)]
	_views["cu_duck"] = ["Life/Egg_Duck", Vector3(-16.0, 7.0, -16.0), Vector3(0, 3.0, 0)]
	for key: String in ["pirates", "shipwreck", "throne", "kraken", "electra"]:
		var e: Array = []
		for x in LifeLayout.eggs():
			if x[0] == key:
				e = x
		var ep: Vector3 = LifeLayout.egg_position(e)
		var sd: Vector2 = (s[e[3]] as Dictionary).get("dir", Vector2(0, 1))
		var fd := sd.rotated(0.6)
		var dd2: float = {"pirates": 95.0, "shipwreck": 70.0, "throne": 45.0, "kraken": 105.0, "electra": 45.0}[key]
		var aa2: float = {"pirates": 22.0, "shipwreck": 20.0, "throne": 14.0, "kraken": 34.0, "electra": 16.0}[key]
		var cp := Vector3(ep.x + fd.x * dd2, maxf(ep.y, 0.0) + aa2, ep.z + fd.y * dd2)
		cp.y = maxf(cp.y, Island.grid_height(cp.x, cp.z) + 6.0)
		_views["cu_" + key] = [cp, ep + Vector3(0, 4.0, 0)]
	var fs: Dictionary = s["falls"]
	var fdir: Vector2 = fs["dir"]
	var fpool := Vector2(fs["pos"].x, fs["pos"].z) + fdir * 20.0
	var fpy := Island.grid_height(fpool.x, fpool.y)
	var fcam := fpool + fdir * 120.0 + Vector2(-fdir.y, fdir.x) * 25.0
	var pcam := fpool + fdir * 48.0 + Vector2(-fdir.y, fdir.x) * 10.0
	# Village: from the lagoon side, 150 m and 60 m from the houses behind the beach road.
	var vl := VillageLayout.data()
	var vsea: Vector2 = vl["to_sea"]
	var vside: Vector2 = vl["along"]
	var vroad: Callable = vl["road_at"]
	var vt: Vector2 = (vl["vc"] as Vector2) + vside * -10.0 + vsea * (float(vroad.call(-10.0)) - 6.0)
	var vty := Island.grid_height(vt.x, vt.y)
	var v150 := vt + (vsea * 0.94 + vside * 0.34).normalized() * 150.0
	var v60 := vt + (vsea * 0.9 + vside * 0.44).normalized() * 60.0
	_views["village_150"] = [Vector3(v150.x, vty + 40.0, v150.y), Vector3(vt.x, vty + 3.0, vt.y)]
	_views["village_60"] = [Vector3(v60.x, vty + 14.0, v60.y), Vector3(vt.x, vty + 3.0, vt.y)]
	var vcu := vt + (vsea * 0.6 + vside * -0.8).normalized() * 30.0
	var vtc: Vector2 = (vl["vc"] as Vector2) + vsea * 40.0
	_views["village_top"] = [Vector3(vtc.x, 330.0, vtc.y + 1.0), Vector3(vtc.x, 0.0, vtc.y)]
	var vshore: Callable = vl["shore_at"]
	var vb := (vl["vc"] as Vector2) + vside * 45.0 + vsea * (float(vshore.call(45.0)) - 14.0)
	var vbc := vb + vsea * 26.0 - vside * 14.0
	_views["village_boats"] = [Vector3(vbc.x, 6.0, vbc.y), Vector3(vb.x, 1.0, vb.y)]
	_views["village_cu"] = [Vector3(vcu.x, vty + 5.0, vcu.y), Vector3(vt.x, vty + 2.5, vt.y)]
	# World views from preview_world.gd (renderer parity checks with the whole world built).
	_views["overview"] = [Vector3(-2600.0, 1500.0, 2600.0), Vector3(400.0, 0.0, -300.0)]
	_views["beach"] = [Vector3(-700.0, 45.0, 1100.0), Vector3(400.0, 20.0, 400.0)]
	_views["hills_low"] = [Vector3(-700.0, 120.0, 560.0), Vector3(-200.0, 60.0, 200.0)]
	# Low on the jetty, looking out along it, and back at the village from its end.
	var vj: Dictionary = vl["jetty"]
	var vjs: Vector2 = vj["start"]
	var vjd: Vector2 = vj["dir"]
	var vje := vjs + vjd * float(vj["len"])
	var vjc := vjs + vjd * 15.0
	_views["village_pier"] = [Vector3(vjc.x, 2.9, vjc.y), Vector3(vje.x + vjd.x * 20.0, 3.0, vje.y + vjd.y * 20.0)]
	var vjb := vje + vjd * 1.0
	_views["village_pier_back"] = [Vector3(vjb.x, 2.9, vjb.y), Vector3(vt.x, vty + 4.0, vt.y)]
	var v300 := vt + (vsea * 0.94 + vside * 0.34).normalized() * 320.0
	_views["village_300"] = [Vector3(v300.x, vty + 70.0, v300.y), Vector3(vt.x, vty + 3.0, vt.y)]
	var ccam := fpool + fdir * 140.0
	_views["falls_140"] = [Vector3(ccam.x, maxf(fpy + 45.0, Island.grid_height(ccam.x, ccam.y) + 10.0), ccam.y), Vector3(fpool.x, fpy + 15.0, fpool.y)]
	_views["falls_pool"] = [Vector3(pcam.x, maxf(fpy + 9.0, Island.grid_height(pcam.x, pcam.y) + 5.0), pcam.y), Vector3(fpool.x, fpy + 20.0, fpool.y)]
	_views["cu_falls"] = [Vector3(fcam.x, maxf(fpy + 30.0, Island.grid_height(fcam.x, fcam.y) + 12.0), fcam.y), Vector3(fpool.x, fpy + 22.0, fpool.y)]
	var shp_site: Dictionary = s["pirate_ship"]
	var shp := Vector2(shp_site["pos"].x, shp_site["pos"].z)
	var shd: Vector2 = shp_site["dir"]
	# Seen from the main island side, the way an approaching pilot meets it.
	_views["pirate_approach"] = [Vector3(shp.x + shd.x * 600.0, 140.0, shp.y + shd.y * 600.0), Vector3(shp.x, 8.0, shp.y)]
	_views["cu_pirate_ship"] = [Vector3(shp.x + shd.x * 55.0 - shd.y * 25.0, 14.0, shp.y + shd.y * 55.0 + shd.x * 25.0), Vector3(shp.x, 9.0, shp.y)]
	_views["cu_beach"] = [bp + Vector3(bd.x * 22.0 + bd.y * 26.0, 7.0, bd.y * 22.0 - bd.x * 26.0), bp + Vector3(-bd.x * 6.0, 0.5, -bd.y * 6.0)]
	# Gallery stage offshore of the main beach: people / beach props / birds side by side.
	_gallery_at = bp + Vector3(bd.x * 330.0, 0.0, bd.y * 330.0)
	var g := _gallery_at
	_views["gallery"] = [g + Vector3(0.0, 3.2, 13.0), g + Vector3(0.0, 1.0, 0.0)]
	_views["gallery_far"] = [g + Vector3(0.0, 30.0, 80.0), g + Vector3(0.0, 1.0, 0.0)]
	_views["gallery_birds"] = [g + Vector3(0.0, 7.0, 7.0), g + Vector3(0.0, 7.0, -2.0)]


func _run() -> void:
	var life := get_node("Life")
	for v in _order:
		if not _views.has(v):
			print("PREVIEW unknown view ", v)
			continue
		var pv: Array = _views[v]
		if (v as String).begins_with("gallery") and not _gallery_built:
			_build_gallery(life)
		if pv[0] is String:
			var target := get_node_or_null(pv[0]) as Node3D
			if target == null:
				print("PREVIEW missing node ", pv[0])
				continue
			for i in _frames:
				var tx := target.global_transform
				var yaw_only := Transform3D(Basis(Vector3.UP, tx.basis.get_euler().y), tx.origin)
				_cam.look_at_from_position(yaw_only * (pv[1] as Vector3), yaw_only * (pv[2] as Vector3), Vector3.UP)
				_plane.global_position = _cam.global_position
				await get_tree().process_frame
			pv = [_cam.global_position, Vector3.ZERO]
		else:
			_cam.look_at_from_position(pv[0], pv[1], Vector3.UP)
			_plane.global_position = pv[0] if not (v as String).begins_with("gallery") else Vector3(0, 5000, 0)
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
			if _breakdown:
				# Per Life child: primitives saved by hiding it (largest first).
				await RenderingServer.frame_post_draw
				var full := rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
				var rows: Array = []
				for ch in life.get_children():
					if not (ch is Node3D) or not (ch as Node3D).visible:
						continue
					(ch as Node3D).visible = false
					await RenderingServer.frame_post_draw
					await RenderingServer.frame_post_draw
					var dp := full - rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
					(ch as Node3D).visible = true
					if dp > 3000:
						rows.append([dp, ch.name])
				rows.sort_custom(func(x: Array, y: Array) -> bool: return x[0] > y[0])
				for r in rows.slice(0, 15):
					print("PREVIEW life_part view=%s %s primitives=%d" % [v, r[1], r[0]])
				await RenderingServer.frame_post_draw
		print("PREVIEW view=%s cam=%s draw_calls=%d objects=%d primitives=%d found=%d -> %s" % [v, str(pv[0].round()),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
			rs.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME), life.discovery.count(), path])
	get_tree().quit()


## Specimen stage: every person pose / several outfits, beach props and a few birds,
## built with the Life module's own materials so they render exactly as in the world.
func _build_gallery(life: Node) -> void:
	_gallery_built = true
	var g := _gallery_at
	var sb := LifeMeshBuilder.new()
	sb.box(Transform3D(Basis(), Vector3(0, -0.4, 0)), Vector3(30.0, 0.6, 12.0), Color(0.86, 0.78, 0.60, 0.95))
	LifeModels.umbrella(sb, Vector3(-10.0, 0.2, -2.5), Color(0.95, 0.25, 0.2, 0.8), Color(0.97, 0.97, 0.95, 0.8), 0.08)
	LifeModels.towel(sb, Transform3D(Basis(Vector3.UP, 0.2), Vector3(-10.5, 0.22, 0.5)), Color(0.2, 0.55, 0.9, 0.9))
	LifeModels.lounger(sb, Transform3D(Basis(Vector3.UP, -0.3), Vector3(-7.0, 0.2, -1.5)))
	LifeModels.lounger(sb, Transform3D(Basis(Vector3.UP, -0.1), Vector3(-5.6, 0.2, -1.8)))
	LifeModels.umbrella(sb, Vector3(9.5, 0.2, -2.0), Color(0.2, 0.6, 0.95, 0.8), Color(0.98, 0.85, 0.2, 0.8), -0.06)
	var stage := MeshInstance3D.new()
	stage.mesh = sb.to_mesh(life.props_mat)
	stage.position = g
	add_child(stage)
	# People: 4 standing outfits, 2 wavers, a sitter and a sunbather.
	var pb := LifeMeshBuilder.new()
	LifeModels.person(pb)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_custom_data = true
	mm.mesh = pb.to_mesh(life.people_mat)
	var specs := [[-3.5, 0, 0.13, 0.0], [-2.3, 0, 0.42, 0.0], [-1.1, 0, 0.71, 0.0], [0.1, 0, 0.93, 0.0],
		[1.4, 0, 0.27, 1.0], [2.7, 0, 0.58, 1.0], [4.2, 3, 0.36, 0.0], [6.3, 1, 0.84, 0.0]]
	mm.instance_count = specs.size()
	for i in specs.size():
		var sp: Array = specs[i]
		var y := 0.2 + (0.45 if int(sp[1]) == 3 else 0.0)
		mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, PI).scaled(Vector3.ONE * LifeWorld.PERSON_SCALE), g + Vector3(sp[0], y, 0.0)))
		mm.set_instance_custom_data(i, Color(float(sp[1]), sp[2], fmod(i * 0.37, 1.0), sp[3]))
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mm.custom_aabb = AABB(Vector3(-20, -5, -20), Vector3(40, 10, 40))
	add_child(mmi)
	# Birds hovering above the stage (orbit radius ~0, so they stay put and flap).
	var bb := LifeMeshBuilder.new()
	LifeModels.bird(bb)
	var bm := MultiMesh.new()
	bm.transform_format = MultiMesh.TRANSFORM_3D
	bm.use_custom_data = true
	bm.mesh = bb.to_mesh(life.birds_mat)
	bm.instance_count = 4
	for i in 4:
		var bx := Transform3D(Basis().scaled(Vector3.ONE * 1.6), g + Vector3(-3.0 + i * 2.2, 4.0, -2.0))
		bm.set_instance_transform(i, bx)
		bm.set_instance_custom_data(i, Color(0.01, 0.0001, 1.2 + i * 0.9, 1.0 if i == 3 else 0.0))
	bm.custom_aabb = AABB(Vector3(-20, -10, -20), Vector3(40, 20, 40))
	var bmi := MultiMeshInstance3D.new()
	bmi.multimesh = bm
	add_child(bmi)
