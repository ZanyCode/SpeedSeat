extends Node3D
## Hero screenshots: builds the world like the game (all world modules, the Cessna model on
## a stand-in aircraft node), then frames a curated list of shots, each at its own hour,
## and saves one PNG per shot. Render in Forward+ at the wanted size, e.g.
##   godot --path flightsim --rendering-driver vulkan --resolution 1920x1080 \
##       res://tests/hero_shots.tscn -- --out=/some/dir [--shots=03,07] [--frames=12]
## File names are "<nn>_<german_caption>.png". The shots are built from the world layout
## (LifeLayout / VillageLayout / AirportLayout), so they follow layout changes.

const MODULES := [
	["Environment", "res://scripts/world/environment_builder.gd"],
	["Island", "res://scripts/world/island.gd"],
	["Water", "res://scripts/world/water.gd"],
	["Airport", "res://scripts/world/airport.gd"],
	["Vegetation", "res://scripts/world/vegetation.gd"],
	["Village", "res://scripts/world/village.gd"],
	["Life", "res://scripts/world/life/life.gd"],
]
const MODEL := "res://scripts/aircraft/cessna_model.gd"
const EYE_POINT := Vector3(-0.28, 0.43, -0.42)   # keep in sync with model_ids.EYE_POINT

## Minimal stand-in for the Aircraft node: the public state the model and Life read.
class HeroAircraft extends Node3D:
	var elevator := 0.0
	var aileron := 0.0
	var rudder := 0.0
	var flaps := 0.0
	var throttle := 0.65
	var rpm := 2350.0
	var airspeed_kt := 95.0
	var altitude_ft := 500.0
	var vertical_speed_fpm := 0.0
	var heading_deg := 90.0
	var pitch_deg := 0.0
	var roll_deg := 0.0
	var on_ground := false
	var velocity := Vector3.ZERO
	var accel_body_g := Vector3(0, 1, 0)

var _cam: Camera3D
var _plane: HeroAircraft
var _model: Node3D
var _env: Node
var _out := "user://hero"
var _frames := 12
var _only: PackedStringArray = []
## [file name, hour, camera, look, fov, plane transform or null, cockpit]
## (cockpit shots: look.x = head pitch in degrees, camera unused)
var _shots: Array = []


func _ready() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else ""
	_out = args.get("out", _out)
	_frames = int(args.get("frames", "12"))
	if args.has("shots"):
		_only = (args["shots"] as String).split(",")
	_plane = HeroAircraft.new()
	_plane.name = "Aircraft"
	add_child(_plane)
	if ResourceLoader.exists(MODEL):
		_model = (load(MODEL) as Script).new()
		_model.name = "CessnaModel"
		_plane.add_child(_model)
	for m in MODULES:
		if not ResourceLoader.exists(m[1]):
			continue
		var script: Script = load(m[1])
		if script == null or not script.can_instantiate():
			continue
		var node: Node = script.new()
		node.name = m[0]
		if m[0] == "Life":
			node.discovery.path = "user://hero_life.cfg"
			var cfg := ConfigFile.new()
			cfg.save("user://hero_life.cfg")
		add_child(node)
	_env = get_node_or_null("Environment")
	GraphicsSettings.apply(self)
	# Hide Life's discovery toasts.
	var life := get_node_or_null("Life")
	if life:
		for ch in life.get_children():
			if ch is CanvasLayer:
				ch.visible = false
	_cam = Camera3D.new()
	_cam.far = 30000.0
	_cam.near = 0.3
	add_child(_cam)
	_cam.make_current()
	_build_shots()
	DirAccess.make_dir_recursive_absolute(_out)
	_run.call_deferred()


## Plane transform: position, heading (deg, 0 = north / -Z, 90 = east), pitch and bank (deg).
static func _plane_xf(p: Vector3, heading: float, pitch := 0.0, bank := 0.0) -> Transform3D:
	var b := Basis(Vector3.UP, -deg_to_rad(heading)) * Basis(Vector3.RIGHT, deg_to_rad(pitch)) \
		* Basis(Vector3.BACK, deg_to_rad(-bank))
	return Transform3D(b, p)


func _build_shots() -> void:
	var s := LifeLayout.sites()
	var rc := AirportLayout.RUNWAY_CENTER
	var thr09 := rc.x - AirportLayout.RUNWAY_LENGTH * 0.5
	var thr27 := rc.x + AirportLayout.RUNWAY_LENGTH * 0.5
	var glide := tan(deg_to_rad(3.0))

	# 1. The Cessna in chase view over the lagoon, heading for the island.
	var bp: Vector3 = (s["beach"] as Dictionary)["pos"]
	var p1 := Vector3(bp.x + 420.0, 95.0, bp.z + 380.0)
	var h1 := rad_to_deg(atan2(-(p1.x - bp.x) + 150.0, (p1.z - bp.z) - 200.0))   # towards the island
	var x1 := _plane_xf(p1, h1, 2.0, -14.0)
	var f1 := -x1.basis.z
	var r1 := x1.basis.x
	_shots.append(["01_cessna_ueber_der_lagune", 17.25, p1 - f1 * 15.0 + r1 * 7.5 + Vector3(0, 3.6, 0),
		p1 + f1 * 8.0 + Vector3(0, -1.0, 0), 58.0, x1, false])

	# 2. Cockpit on final approach to runway 09 (3 degree slope, 650 m out), looking down
	# over the glare shield at the runway.
	var d2 := 650.0
	var p2 := Vector3(thr09 - d2, rc.y + d2 * glide + 15.0 + 1.2, rc.z + 0.3)
	_shots.append(["02_cockpit_anflug_piste_09", 17.25, Vector3.ZERO, Vector3(-6.0, 0, 0), 75.0,
		_plane_xf(p2, 90.0, 0.0, 0.0), true])

	# 3. The village from 150 m (as preview_life village_150).
	var vl := VillageLayout.data()
	var vsea: Vector2 = vl["to_sea"]
	var vside: Vector2 = vl["along"]
	var vroad: Callable = vl["road_at"]
	var vt: Vector2 = (vl["vc"] as Vector2) + vside * -10.0 + vsea * (float(vroad.call(-10.0)) - 6.0)
	var vty := Island.grid_height(vt.x, vt.y)
	var v150 := vt + (vsea * 0.94 + vside * 0.34).normalized() * 150.0
	_shots.append(["03_das_dorf", 17.25, Vector3(v150.x, vty + 40.0, v150.y), Vector3(vt.x, vty + 3.0, vt.y), 60.0, null, false])

	# 4. Hidden Falls, looking up the gorge from the open side (sun on the falls).
	var fs: Dictionary = s["falls"]
	var fpos: Vector3 = fs["pos"]
	var fp2 := Vector2(fpos.x, fpos.z)
	var fdir := _valley_dir(fp2, fs["dir"])
	var fside := Vector2(-fdir.y, fdir.x)
	var fpool := fp2 + fdir * 20.0
	var fpy := Island.grid_height(fpool.x, fpool.y)
	var fcam := fpool + fdir * 150.0 - fside * 10.0
	_shots.append(["04_versteckter_wasserfall", 16.7,
		Vector3(fcam.x, maxf(fpy + 42.0, Island.grid_height(fcam.x, fcam.y) + 20.0), fcam.y),
		Vector3(fpool.x, fpy + 14.0, fpool.y), 50.0, null, false])

	# 5. The volcano: crater rim with the SPEEDSEAT letters on the flank below it.
	var peak: Vector4 = Island.PEAKS[0]
	var crater := Vector3(peak.x, 380.0, peak.y)
	var lpos: Vector3 = (s["letters"] as Dictionary)["pos"]
	var to_l := (Vector3(lpos.x, 0, lpos.z) - Vector3(peak.x, 0, peak.y)).normalized()
	var perp := Vector3(-to_l.z, 0.0, to_l.x)
	var c5 := Vector3(peak.x, 0, peak.y) + (to_l * 1.0 + perp * 0.45).normalized() * 1050.0 + Vector3(0, 560.0, 0)
	_shots.append(["05_vulkan_mit_krater", 17.25, c5, crater.lerp(lpos, 0.45), 55.0, null, false])

	# 6. The pirate galleon close-up.
	var ship: Vector3 = (s["pirate_ship"] as Dictionary)["pos"]
	_shots.append(["06_piratengaleone", 17.0, ship + Vector3(46.0, 8.0, -40.0), ship + Vector3(-3.0, 9.0, 0.0), 58.0, null, false])

	# 7. Dusk: the Cessna on final for runway 27 into the afterglow, lights and PAPI on.
	var d7 := 650.0
	var p7 := Vector3(thr27 + d7, rc.y + d7 * glide + 15.0 + 1.2, rc.z)
	var x7 := _plane_xf(p7, 270.0, 1.0, 0.0)
	_shots.append(["07_daemmerungsanflug_mit_pistenbefeuerung", 18.35, p7 + Vector3(22.0, 6.5, 6.0),
		Vector3(thr27 - 250.0, rc.y, rc.z), 55.0, x7, false])

	# 8. The sunset sea, the Cessna small against the afterglow.
	var c8 := Vector3(300.0, 120.0, 1400.0)
	var l8 := Vector3(-2500.0, 40.0, 1600.0)
	var p8 := c8 + (l8 - c8).normalized() * 42.0 + Vector3(-4.0, -6.5, 7.0)
	_shots.append(["08_sonnenuntergang_ueber_dem_meer", 18.2, c8, l8, 60.0, _plane_xf(p8, 262.0, 1.0, 12.0), false])

	# 9. The village at night (as preview_life village_300).
	var v300 := vt + (vsea * 0.94 + vside * 0.34).normalized() * 320.0
	_shots.append(["09_das_dorf_bei_nacht", 19.4, Vector3(v300.x, vty + 70.0, v300.y), Vector3(vt.x, vty + 3.0, vt.y), 60.0, null, false])

	# 10. Easter egg: the lost Electra (Amelia Earhart's plane) in the jungle.
	var ek: Array = []
	for e in LifeLayout.eggs():
		if e[0] == "electra":
			ek = e
	if not ek.is_empty():
		var ep: Vector3 = LifeLayout.egg_position(ek)
		var sd: Vector2 = (s[ek[3]] as Dictionary).get("dir", Vector2(0, 1))
		var fd := sd.rotated(0.6)
		var c10 := Vector3(ep.x + fd.x * 40.0, 0.0, ep.z + fd.y * 40.0)
		c10.y = maxf(ep.y + 14.0, Island.grid_height(c10.x, c10.z) + 6.0)
		_shots.append(["10_die_verschollene_electra", 17.25, c10, ep + Vector3(0, 1.5, 0), 55.0, null, false])


func _valley_dir(p: Vector2, facing: Vector2) -> Vector2:
	var best := facing
	var best_h := INF
	for i in 36:
		var a := TAU * i / 36.0
		var dv := Vector2(cos(a), sin(a))
		if dv.dot(facing) < 0.0:
			continue
		var q := p + dv * 150.0
		var h := Island.grid_height(q.x, q.y)
		if h < best_h:
			best_h = h
			best = dv
	return best


func _above(p: Vector2, agl: float, min_y: float) -> Vector3:
	return Vector3(p.x, maxf(Island.grid_height(p.x, p.y) + agl, min_y), p.y)


func _run() -> void:
	for sh: Array in _shots:
		var name_: String = sh[0]
		if not _only.is_empty() and not (name_.substr(0, 2) in _only):
			continue
		if _env and _env.has_method("set_hour"):
			_env.call("set_hour", float(sh[1]))
		var cockpit: bool = sh[6]
		if sh[5] is Transform3D:
			var xf: Transform3D = sh[5]
			_plane.visible = true
			_plane.global_transform = xf
			var e := xf.basis.get_euler()
			_plane.heading_deg = fposmod(-rad_to_deg(e.y), 360.0)
			_plane.pitch_deg = rad_to_deg(e.x)
			_plane.roll_deg = -rad_to_deg(e.z)
			_plane.velocity = -xf.basis.z * 48.0
			_plane.altitude_ft = xf.origin.y * 3.28
		else:
			# No Cessna in this shot: park it out of sight (Life still finds "Aircraft").
			_plane.visible = false
			_plane.global_position = sh[2] + Vector3(0, 3000.0, 0)
		if _model and "show_pilot" in _model:
			_model.set("show_pilot", not cockpit)
		_cam.fov = float(sh[4])
		_cam.near = 0.05 if cockpit else 0.3
		var t0 := Time.get_ticks_msec()
		var n := 0
		# Enough frames (and >= 1.2 s, so the half-second light updates of the village and
		# the airport catch the new hour).
		while n < _frames or Time.get_ticks_msec() - t0 < 1200:
			if cockpit:
				var head := Basis(Vector3.RIGHT, deg_to_rad((sh[3] as Vector3).x))
				_cam.global_transform = _plane.global_transform * Transform3D(head, EYE_POINT)
			else:
				_cam.look_at_from_position(sh[2], sh[3], Vector3.UP)
			await get_tree().process_frame
			n += 1
		await RenderingServer.frame_post_draw
		var img := get_viewport().get_texture().get_image()
		var path := "%s/%s.png" % [_out, name_]
		img.save_png(path)
		print("HERO shot=%s hour=%.2f -> %s" % [name_, float(sh[1]), path])
	print("HERO done")
	get_tree().quit()
