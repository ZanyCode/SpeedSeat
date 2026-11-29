extends Node3D
## Cinematic flythrough (attract / demo reel): builds the world like the game, flies a
## smooth spline camera through the hero spots while the hour runs from late afternoon into
## sunset, and quits at the end. A scripted Cessna takes off from runway 09 at the start.
##
## Movie Maker render (1280x720, 30 fps), then mp4:
##   godot --path flightsim --rendering-driver opengl3 --resolution 1280x720 --fixed-fps 30 \
##       --write-movie /tmp/cine/frame.png res://tests/cinematic.tscn
##   ffmpeg -framerate 30 -i /tmp/cine/frame%08d.png -c:v libx264 -crf 23 -pix_fmt yuv420p out.mp4
## User args (after `--`): --speed=1.0
## (time scale, e.g. 3 for a quick preview), --start=<s> (skip ahead), --print (keyframes).

const MODULES := [
	["Environment", "res://scripts/world/environment_builder.gd"],
	["Island", "res://scripts/world/island.gd"],
	["Water", "res://scripts/world/water.gd"],
	["Airport", "res://scripts/world/airport.gd"],
	["Vegetation", "res://scripts/world/vegetation.gd"],
	["Village", "res://scripts/world/village.gd"],
	["Life", "res://scripts/world/life/life.gd"],
]
const MODEL := preload("res://scripts/aircraft/cessna_model.gd")
const TAKEOFF_LEN := 12.0

## Minimal stand-in for the Aircraft node: the public state the model and Life read.
class FakeAircraft extends Node3D:
	var elevator := 0.0
	var aileron := 0.0
	var rudder := 0.0
	var flaps := 0.0
	var throttle := 1.0
	var rpm := 2550.0
	var airspeed_kt := 0.0
	var altitude_ft := 0.0
	var vertical_speed_fpm := 0.0
	var heading_deg := 90.0
	var pitch_deg := 0.0
	var roll_deg := 0.0
	var on_ground := true
	var velocity := Vector3.ZERO
	var accel_body_g := Vector3(0, 1, 0)

var _cam: Camera3D
var _plane: FakeAircraft
var _env: Node
var _keys: Array = []      # [time, cam pos, look target]
var _t := 0.0
var _speed := 1.0
## Hour per time [t, hour]: afternoon sun for the island shots (the falls gorge lit), golden
## light on the galleon, then a hard cut to dusk for the final approach with the lights on.
const HOURS := [[0.0, 16.7], [36.0, 16.95], [55.0, 17.5], [55.01, 18.15], [75.0, 18.42]]
var _duration := 0.0
var _last_hour := -1.0
var _debug := false
var _until := INF


func _ready() -> void:
	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else ""
	_speed = float(args.get("speed", "1.0"))
	_plane = FakeAircraft.new()
	_plane.name = "Aircraft"
	add_child(_plane)
	var model: Node3D = MODEL.new()
	model.name = "CessnaModel"
	_plane.add_child(model)
	for m in MODULES:
		if not ResourceLoader.exists(m[1]):
			continue
		var script: Script = load(m[1])
		if script == null or not script.can_instantiate():
			continue
		var node: Node = script.new()
		node.name = m[0]
		if m[0] == "Life":
			node.discovery.path = "user://cinematic_life.cfg"
		add_child(node)
	_env = get_node_or_null("Environment")
	GraphicsSettings.apply(self)
	_cam = Camera3D.new()
	_cam.far = 30000.0
	_cam.near = 0.3
	_cam.fov = 62.0
	add_child(_cam)
	_cam.make_current()
	_build_keys()
	_t = float(args.get("start", "0"))
	_debug = args.has("debug")
	_until = float(args.get("until", "1e9"))
	if args.has("print"):
		for shot in _keys:
			for k in shot[1]:
				print("CINE shot t0=%.0f key t=%.1f cam=%s look=%s" % [shot[0], k[0], k[1], k[2]])
	print("CINE duration=%.1f s" % _duration)
	_update(0.0)


## Shots through the hero spots (hard cuts between them), built from the world layout at
## runtime. Each shot: [start time, [[local time, camera, look target], ...]]. Shot 0 is the
## take-off, tracked relative to the plane (see _takeoff_cam).
func _build_keys() -> void:
	var s := LifeLayout.sites()
	var sh := _keys
	sh.append([0.0, [[0.0, Vector3.ZERO, Vector3.ZERO], [TAKEOFF_LEN, Vector3.ZERO, Vector3.ZERO]]])
	# 2. Lagoon and the rubber duck, then close along the village waterfront (houses,
	# church, jetty and boats) at 150-250 m.
	var beach: Vector3 = (s["beach"] as Dictionary)["pos"]
	var vcen := Island.VILLAGE_CENTER
	sh.append([12.0, [
		[0.0, Vector3(640.0, 80.0, 1180.0), Vector3(beach.x, 0.0, beach.z)],
		[5.5, Vector3(980.0, 50.0, 930.0), Vector3(vcen.x, 8.0, vcen.y + 60.0)],
		[13.0, Vector3(vcen.x + 190.0, 36.0, vcen.y + 150.0), Vector3(vcen.x - 10.0, 10.0, vcen.y)]]])
	# 3. Up the barranca to Hidden Falls (lit from the sun side), ending close and above it.
	var fs: Dictionary = s["falls"]
	var fpos: Vector3 = fs["pos"]
	var fp2 := Vector2(fpos.x, fpos.z)
	var fdir := _valley_dir(fp2, fs["dir"])
	var side2 := Vector2(-fdir.y, fdir.x)
	sh.append([25.0, [
		[0.0, _above(fp2 + fdir * 430.0 + side2 * 40.0, 70.0, fpos.y + 60.0), fpos + Vector3(0, 20, 0)],
		[5.5, _above(fp2 + fdir * 200.0 - side2 * 15.0, 45.0, fpos.y + 45.0), fpos + Vector3(0, 12, 0)],
		[11.0, _above(fp2 + fdir * 70.0, 30.0, fpos.y + 40.0), fpos + Vector3(0, 8, 0)]]])
	# 4. High over the crater (steam and the sea behind), then the SPEEDSEAT letters.
	var peak: Vector4 = Island.PEAKS[0]
	var vc := Vector3(peak.x, peak.w, peak.y)
	var crater := Vector3(peak.x, 350.0, peak.y)
	var lpos: Vector3 = (s["letters"] as Dictionary)["pos"]
	var to_l := (Vector3(lpos.x, 0, lpos.z) - Vector3(vc.x, 0, vc.z)).normalized()
	var to_f := (Vector3(fpos.x, 0, fpos.z) - Vector3(vc.x, 0, vc.z)).normalized()
	var perp := Vector3(-to_l.z, 0.0, to_l.x)
	if perp.dot(to_f) < 0.0:
		perp = -perp
	var vg := Vector3(vc.x, 0.0, vc.z)
	var ldist := Vector2(lpos.x - vc.x, lpos.z - vc.z).length()
	sh.append([36.0, [
		# Starts on the letters' front (seaward) side, so they never read mirrored.
		[0.0, vg + perp * 520.0 + to_l * (ldist + 260.0) + Vector3(0, 600.0, 0), crater],
		[4.0, vg + (perp * 0.5 + to_l).normalized() * 600.0 + Vector3(0, 500.0, 0), crater.lerp(lpos, 0.25)],
		[10.0, lpos + to_l * 420.0 + perp * 60.0 + Vector3(0, 150.0, 0), lpos]]])
	# 5. Low pass close by the galleon (the cay and its smoke stay out of frame).
	var ship: Vector3 = (s["pirate_ship"] as Dictionary)["pos"]
	sh.append([46.0, [
		[0.0, ship + Vector3(150.0, 18.0, -120.0), ship + Vector3(0, 8, 0)],
		[9.0, ship + Vector3(-20.0, 11.0, -85.0), ship + Vector3(-5.0, 6, 0)]]])
	# 6. Dusk: final approach to runway 27 from the east past the lit village, into the
	# afterglow, ending with the runway lights ahead.
	var rc := AirportLayout.RUNWAY_CENTER
	var thr27 := rc.x + AirportLayout.RUNWAY_LENGTH * 0.5
	sh.append([55.0, [
		[0.0, Vector3(thr27 + 1350.0, rc.y + 95.0, rc.z - 15.0), Vector3(vcen.x - 150.0, 8.0, vcen.y - 20.0)],
		[8.0, Vector3(thr27 + 800.0, rc.y + 52.0, rc.z - 5.0), Vector3(thr27 - 200.0, 6.0, rc.z + 20.0)],
		[14.0, Vector3(thr27 + 500.0, rc.y + 62.0, rc.z), Vector3(rc.x + 100.0, 0.0, rc.z)],
		[20.0, Vector3(thr27 + 190.0, rc.y + 58.0, rc.z), Vector3(rc.x - 200.0, 0.0, rc.z)]]])
	_duration = 75.0


## Point at least `agl` above the ground at `p`, and at least `min_y`.
## Open side of the barranca below the falls: the direction (within 90 degrees of the site's
## facing) in which the ground drops lowest 150 m out, so the camera looks up the gorge.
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


func _process(delta: float) -> void:
	_t += delta * _speed
	_update(delta)
	if _debug and fmod(_t, 1.0) < delta * _speed:
		print("CINE t=%.1f cam=%s fwd=%s plane=%s" % [_t, _cam.global_position, -_cam.global_basis.z, _plane.global_position])
	if _t >= minf(_duration, _until):
		print("CINE done")
		get_tree().quit()


func _update(_delta: float) -> void:
	var t := clampf(_t, 0.0, _duration)
	_fly_plane(t)
	var pos: Vector3
	var look: Vector3
	if t < TAKEOFF_LEN:
		var c := _takeoff_cam(t)
		pos = c[0]
		look = c[1]
	else:
		var shot: Array = _keys[0]
		for sh in _keys:
			if t >= float(sh[0]):
				shot = sh
		var lt := t - float(shot[0])
		pos = _spline(shot[1], lt, 1)
		look = _spline(shot[1], lt, 2)
	# Never below the ground / sea along the way.
	pos.y = maxf(pos.y, maxf(Island.grid_height(pos.x, pos.z), 0.0) + 6.0)
	_cam.global_position = pos
	if look.distance_to(pos) > 0.5:
		_cam.look_at(look, Vector3.UP)
	# Hour: smooth from late afternoon into sunset (eased so the light change is gentle).
	var h := _hour_at(t)
	if _env and absf(h - _last_hour) > 0.0005 and _env.has_method("set_hour"):
		_env.call("set_hour", h)
		_last_hour = h


## Take-off shot: the camera starts ahead of the Cessna off its right wing, lets it roll
## past, then slows and rises while the plane lifts off and climbs away.
func _takeoff_cam(t: float) -> Array:
	var p := _plane.global_position
	var u := clampf(t / TAKEOFF_LEN, 0.0, 1.0)
	var e := smoothstep(0.0, 1.0, u)
	var off := Vector3(lerpf(22.0, -55.0, e), lerpf(2.5, 14.0, e * e), lerpf(14.0, 34.0, e))
	var look := p + Vector3(lerpf(2.0, 25.0, e), 1.0, 0.0)
	return [p + off, look]


## Scripted take-off along runway 09: roll, rotate at ~65 kt, climb out to the east.
func _fly_plane(t: float) -> void:
	var rc := AirportLayout.RUNWAY_CENTER
	var thr := rc.x - AirportLayout.RUNWAY_LENGTH * 0.5
	var a := 3.6           # m/s^2 ground roll
	var t_rot := 7.5       # rotation (airborne well before the cut at 12 s)
	var v_rot := a * t_rot
	var x: float
	var y := rc.y + 1.15
	var pitch := 0.0
	if t < t_rot:
		x = thr + 30.0 + 0.5 * a * t * t
	else:
		var tc := t - t_rot
		var v := v_rot + 1.2 * tc
		x = thr + 30.0 + 0.5 * a * t_rot * t_rot + v_rot * tc + 0.6 * tc * tc
		y += 4.5 * tc * smoothstep(0.0, 2.5, tc)
		pitch = deg_to_rad(9.0) * smoothstep(0.0, 1.5, tc)
	_plane.global_position = Vector3(x, y, rc.z)
	# Model nose is -Z: yaw -90 deg points it east (+X), then pitch up.
	_plane.basis = Basis(Vector3.UP, -PI * 0.5) * Basis(Vector3.RIGHT, pitch)
	_plane.on_ground = t < t_rot
	_plane.airspeed_kt = minf(a * t, 45.0) * 1.944
	_plane.pitch_deg = rad_to_deg(pitch)
	_plane.altitude_ft = (y - rc.y) * 3.28
	_plane.visible = t < TAKEOFF_LEN + 0.5


func _hour_at(t: float) -> float:
	for i in HOURS.size() - 1:
		var a: Array = HOURS[i]
		var b: Array = HOURS[i + 1]
		if t <= float(b[0]):
			var u := clampf((t - float(a[0])) / maxf(float(b[0]) - float(a[0]), 1e-3), 0.0, 1.0)
			return lerpf(a[1], b[1], smoothstep(0.0, 1.0, u))
	return float(HOURS[-1][1])


## Catmull-Rom through a shot's keys (time-parameterised); `which` 1 = camera, 2 = look.
func _spline(keys: Array, t: float, which: int) -> Vector3:
	var n := keys.size()
	var i := 0
	while i < n - 2 and t > float(keys[i + 1][0]):
		i += 1
	var t0: float = keys[i][0]
	var t1: float = keys[i + 1][0]
	var u := clampf((t - t0) / maxf(t1 - t0, 1e-3), 0.0, 1.0)
	var p1: Vector3 = keys[i][which]
	var p2: Vector3 = keys[i + 1][which]
	# Ends: mirror the neighbour so the shot starts / ends with a steady drift.
	var p0: Vector3 = keys[i - 1][which] if i > 0 else p1 * 2.0 - p2
	var p3: Vector3 = keys[i + 2][which] if i + 2 < n else p2 * 2.0 - p1
	return _catmull(p0, p1, p2, p3, u)


static func _catmull(p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, u: float) -> Vector3:
	var u2 := u * u
	var u3 := u2 * u
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
			+ (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3)
