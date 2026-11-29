class_name Soundscape
extends Node3D
## Sound world around the procedural engine (aircraft.gd): cockpit effects and place-bound
## ambience. Every sound is synthesised once into a looping AudioStreamWAV on a worker thread
## at startup (no audio files, nothing per sample at runtime); at runtime only volumes and
## pitches of ~16 players are steered from the aircraft state and the camera position.
##
## Cockpit (non-positional, "Master" bus):
##   wind      airflow rush, grows with airspeed, louder with the side window open
##             (`window_open`, or the aircraft's `side_window_open` if it has one)
##   buffet    low shaking rumble near the stall (AoA close to the stall AoA)
##   horn      C172 reed stall-warning horn while Aircraft.stall_warning
##   chirp     tyre chirp on touchdown (scaled by sink rate and speed; a thud on grass)
##   roll_*    tyre rumble while rolling: smooth on the runway, bumpy on grass / sand
##   flaps     flap motor whine while the flaps move
## Ambience ("Ambience" bus):
##   surf      waves near the coast, fades with height        (non-positional)
##   birds     jungle birds over forest, peaks at dawn / dusk  (non-positional)
##   insects   cicadas and crickets over forest, dusk / night  (non-positional)
##   Both are masked by the running engine (rpm), so they only come through gently.
##   party     crowd and steel-pan music at the beach bar and the village (3D)
##   gulls     seagulls at the three cays (3D)
##   falls     waterfall roar at Hidden Falls (3D)
##
## Volumes: [audio] master / ambience (0..1) in user://settings.cfg (read-modify-write), set
## from the pause menu via set_volumes(). Pausing fades everything here out.

const RATE := 22050
const RATE_LO := 11025
const SETTINGS_PATH := "user://settings.cfg"
const AMBIENCE_BUS := "Ambience"

## Master / ambience volume (linear 0..1), persisted in [audio].
static var master_volume := 1.0
static var ambience_volume := 1.0
static var _settings_loaded := false

## Side window open (louder wind). The aircraft's own `side_window_open`, if any, wins.
var window_open := false
## Bake on a worker thread (false: bake in _ready, used by the tests).
var bake_async := true
var aircraft: Node = null

var streams := {}            ## name -> AudioStreamWAV
var players := {}            ## name -> AudioStreamPlayer / AudioStreamPlayer3D
var touchdowns := 0          ## chirps / thuds played (tests)
var bake_ms := 0.0

var _ready_to_play := false
var _task := -1
var _baked := {}
var _gain := {}              ## name -> current linear gain (smoothed)
var _pause_gain := 1.0
var _was_on_ground := true
var _last_flaps := 0.0
var _flap_move := 0.0
var _env_timer := 0.0
var _env := {"surf": 0.0, "forest": 0.0, "agl": 1000.0}
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	load_settings()
	_ensure_bus()
	apply_volumes()
	if bake_async:
		_task = WorkerThreadPool.add_task(_bake_all, false, "Soundscape bake")
	else:
		_bake_all()
		_build_players()


func _exit_tree() -> void:
	if _task >= 0:
		WorkerThreadPool.wait_for_task_completion(_task)
		_task = -1


func _process(delta: float) -> void:
	if not _ready_to_play:
		if _task >= 0 and WorkerThreadPool.is_task_completed(_task):
			WorkerThreadPool.wait_for_task_completion(_task)
			_task = -1
			_build_players()
		return
	step(delta)


## One update: steer all players from the aircraft and camera state.
func step(delta: float) -> void:
	if not _ready_to_play:
		return
	var dt := clampf(delta, 0.0, 0.25)
	if (aircraft == null or not is_instance_valid(aircraft)) and get_parent():
		aircraft = get_parent().get_node_or_null("Aircraft")  # built after us in main.gd
	var paused := get_tree() != null and get_tree().paused
	_pause_gain = move_toward(_pause_gain, 0.0 if paused else 1.0, dt / 0.4)
	var cam := get_viewport().get_camera_3d() if get_viewport() else null
	var cam_pos: Vector3 = cam.global_position if cam else (_v3(aircraft, "global_position", Vector3(0, 300, 0)))
	_env_timer -= dt
	if _env_timer <= 0.0:
		_env_timer = 0.25
		_sample_environment(cam_pos)
	_cockpit(dt)
	_ambience(dt, cam_pos)


# ------------------------------------------------------------------ cockpit ---

func _cockpit(dt: float) -> void:
	var a := aircraft
	var tas := _f(a, "true_airspeed", 0.0)
	var aoa := _f(a, "aoa_deg", 0.0)
	var flaps := _f(a, "flaps", 0.0)
	var on_ground := _b(a, "on_ground", false)
	var crashed := _b(a, "crashed", false)
	var gs := _f(a, "ground_speed_kt", 0.0) / Aircraft.MS_TO_KT
	var win := window_open or _b(a, "side_window_open", false)
	# Airflow: quadratic with speed, brighter and louder with the window open.
	var q := clampf(tas / 60.0, 0.0, 1.6)
	var wind := q * q * (0.55 if not win else 1.25)
	_steer("wind", wind, dt, 0.3, 0.75 + 0.45 * q + (0.15 if win else 0.0))
	# Buffet: close to the stall angle, needs some airflow.
	var stall_aoa := Aircraft.STALL_AOA_CLEAN - Aircraft.STALL_AOA_FLAP_DROP * flaps
	var buf := smoothstep(stall_aoa - 3.5, stall_aoa + 1.5, aoa) * clampf(tas / 25.0, 0.0, 1.0)
	if on_ground or crashed:
		buf = 0.0
	_steer("buffet", buf * 0.9, dt, 0.15, 0.8 + 0.4 * q)
	# Stall horn: the reed only sounds with airflow over the inlet.
	var horn := 0.55 if _b(a, "stall_warning", false) and tas > 8.0 and not crashed else 0.0
	_steer("horn", horn, dt, 0.06, 0.97 + 0.06 * clampf((aoa - stall_aoa + 5.0) / 6.0, 0.0, 1.0))
	# Touchdown: chirp on paved ground, a soft thud on grass / sand, scaled by the sink rate.
	var surf := _wheel_surface(a)
	if on_ground and not _was_on_ground and gs > 8.0:
		var sink := maxf(-_f(a, "vertical_speed_fpm", 0.0) / 196.85, 0.3)
		var p: AudioStreamPlayer = players["chirp" if surf == 4 else "thud"]
		p.volume_db = linear_to_db(clampf(0.25 + sink * 0.35, 0.2, 1.0) * _pause_gain)
		p.pitch_scale = _rng.randf_range(0.9, 1.12)
		p.play()
		touchdowns += 1
	_was_on_ground = on_ground
	# Rolling rumble.
	var roll := clampf(gs / 30.0, 0.0, 1.0) if on_ground and not crashed else 0.0
	var paved := surf == 4
	_steer("roll_runway", roll * 0.7 if paved else 0.0, dt, 0.12, 0.6 + 0.8 * roll)
	_steer("roll_grass", (roll * (0.9 if surf == 2 else 0.6)) if not paved else 0.0, dt, 0.12, 0.6 + 0.7 * roll)
	# Flap motor: runs while the flaps move.
	var moving := absf(flaps - _last_flaps) > 1.0e-5 and dt > 0.0
	_last_flaps = flaps
	_flap_move = move_toward(_flap_move, 1.0 if moving else 0.0, dt / 0.15)
	_steer("flaps", _flap_move * 0.35, dt, 0.05, 1.0 + 0.04 * sin(Time.get_ticks_msec() * 0.003))


## Majority surface under the three wheels (Island.Surface: 4 runway, 2 grass, 1 sand ...).
func _wheel_surface(a: Node) -> int:
	if a == null:
		return 4
	var ws: Variant = a.get("wheel_surface")
	if not (ws is PackedInt32Array) or (ws as PackedInt32Array).size() < 3:
		return 4
	var w: PackedInt32Array = ws
	if w[1] == w[2] or w[1] == w[0]:
		return w[1]
	return w[2]


# ----------------------------------------------------------------- ambience ---

func _sample_environment(cam: Vector3) -> void:
	# Coast distance and forest cover around the camera (3 x 3 samples, 60 m apart).
	var surf := 0.0
	var forest := 0.0
	var ground := -1.0e9
	for i in 3:
		for j in 3:
			var x := cam.x + (i - 1) * 60.0
			var z := cam.z + (j - 1) * 60.0
			var cd := Island.coast_distance(x, z)
			surf = maxf(surf, 1.0 - smoothstep(15.0, 260.0, absf(cd)))
			var h := Island.height_at(x, z)
			ground = maxf(ground, h)
			if cd > 25.0 and h < 650.0 and not Island.is_paved(x, z):
				var gi := Island.grid_index(x, z)
				var dry := Island.grid_zones(gi).r
				forest += smoothstep(25.0, 110.0, cd) * (1.0 - 0.7 * dry) / 9.0
	_env["surf"] = surf
	_env["forest"] = forest
	_env["agl"] = cam.y - maxf(ground, 0.0)


func _ambience(dt: float, cam: Vector3) -> void:
	var agl: float = _env["agl"]
	var low := 1.0 - smoothstep(25.0, 320.0, agl)
	var hour := 16.5
	var env_node := get_parent().get_node_or_null("Environment") if get_parent() else null
	if env_node and env_node.get("hour") != null:
		hour = float(env_node.get("hour"))
	var dusk := maxf(_bump(hour, 6.3, 1.4), _bump(hour, 18.6, 1.6))      # dawn / dusk chorus
	var night := 1.0 - smoothstep(5.5, 7.0, hour) + smoothstep(18.5, 20.0, hour)
	night = clampf(night, 0.0, 1.0)
	var forest: float = _env["forest"]
	# A running engine masks the faint jungle sounds (as in a real cockpit): already at idle
	# they drop to about half, at cruise power to a quarter.
	var mask := 1.0 - 0.75 * smoothstep(0.0, 1500.0, _f(aircraft, "rpm", 0.0))
	_steer("surf", float(_env["surf"]) * (0.25 + 0.75 * low) * 0.8, dt, 0.8, 1.0)
	_steer("birds", forest * low * mask * (0.3 + 0.7 * dusk) * (1.0 - 0.8 * night) * 0.45, dt, 0.8, 1.0)
	_steer("insects", forest * low * mask * maxf(dusk, night) * 0.3, dt, 0.8, 1.0)
	# Positional sources: their distance attenuation is done by the 3D players.
	for k: String in players:
		if k.begins_with("party") or k.begins_with("gulls") or k == "falls":
			var p: AudioStreamPlayer3D = players[k]
			var target := 1.0
			if k.begins_with("party"):
				target = 0.75 + 0.25 * night   # livelier at night
			_steer(k, target, dt, 0.5, 1.0, cam.distance_to(p.global_position) < p.max_distance + 50.0)


## Smoothly steer player `k` to linear gain `target` (time constant tc) and pitch.
## Players that are (nearly) silent or out of range are stopped to save mixing.
func _steer(k: String, target: float, dt: float, tc: float, pitch: float, in_range := true) -> void:
	var p: Node = players.get(k)
	if p == null:
		return
	var g: float = _gain.get(k, 0.0)
	var t := target * _pause_gain if in_range else 0.0
	g += (t - g) * (1.0 - exp(-dt / maxf(tc, 0.001)))
	_gain[k] = g
	var audible := g > 0.003
	if p is AudioStreamPlayer:
		var sp := p as AudioStreamPlayer
		sp.volume_db = linear_to_db(maxf(g, 1.0e-4))
		sp.pitch_scale = clampf(pitch, 0.25, 4.0)
		if audible != sp.playing:
			if audible:
				sp.play(_rng.randf() * float(sp.stream.get_length()) * 0.9)
			else:
				sp.stop()
	elif p is AudioStreamPlayer3D:
		var s3 := p as AudioStreamPlayer3D
		s3.volume_db = linear_to_db(maxf(g, 1.0e-4)) + float(s3.get_meta("base_db", 0.0))
		if audible != s3.playing:
			if audible:
				s3.play(_rng.randf() * float(s3.stream.get_length()) * 0.9)
			else:
				s3.stop()


static func _bump(x: float, c: float, w: float) -> float:
	return exp(-pow((x - c) / w, 2.0))


static func _f(o: Object, prop: String, def: float) -> float:
	if o == null:
		return def
	var v: Variant = o.get(prop)
	return float(v) if (v is float or v is int) else def


static func _b(o: Object, prop: String, def: bool) -> bool:
	if o == null:
		return def
	var v: Variant = o.get(prop)
	return bool(v) if v is bool else def


static func _v3(o: Object, prop: String, def: Vector3) -> Vector3:
	if o == null:
		return def
	var v: Variant = o.get(prop)
	return v if v is Vector3 else def


# ------------------------------------------------------------------ players ---

func _build_players() -> void:
	streams = _baked
	var cockpit := ["wind", "buffet", "horn", "roll_runway", "roll_grass", "flaps"]
	for k: String in cockpit:
		_player(k, "Master")
	for k: String in ["chirp", "thud"]:
		var p := AudioStreamPlayer.new()
		p.name = "Snd_" + k
		p.stream = streams[k]
		p.bus = "Master"
		add_child(p)
		players[k] = p
	for k: String in ["surf", "birds", "insects"]:
		_player(k, AMBIENCE_BUS)
	# Positional ambience at the Life sites (layout is static, no Life node needed).
	var sites := LifeLayout.sites()
	var bar: Dictionary = sites.get("beach", {})
	if bar.has("pos"):
		var bp: Vector3 = bar["pos"]
		var bd: Vector2 = bar.get("dir", Vector2(0, 1))
		_player3d("party_bar", "party", bp + Vector3(-bd.x * 6.0, 3.0, -bd.y * 6.0), 22.0, 380.0, 0.0)
	var vc := Island.VILLAGE_CENTER
	_player3d("party_village", "party", Vector3(vc.x, Island.height_at(vc.x, vc.y) + 3.0, vc.y), 18.0, 330.0, -3.0)
	var n := 0
	for key: String in ["castaway_cay", "pirate_cay", "throne_cay"]:
		var s: Dictionary = sites.get(key, {})
		if s.has("pos"):
			var cp: Vector3 = s["pos"]
			_player3d("gulls_%d" % n, "gulls", cp + Vector3(0, 12.0, 0), 30.0, 450.0, 0.0)
			n += 1
	var f: Dictionary = sites.get("falls", {})
	if f.has("pos"):
		var fp: Vector3 = f["pos"]
		var fd: Vector2 = f.get("dir", Vector2(0, 1))
		# Where the water lands (pool in front of the cliff, see LifeEggs._falls).
		var land := Vector2(fp.x, fp.z) + fd * 20.0
		_player3d("falls", "falls", Vector3(land.x, Island.grid_height(land.x, land.y) + 6.0, land.y), 45.0, 1300.0, 4.0)
	_ready_to_play = true
	print("Soundscape: %d sounds baked in %.0f ms (worker thread), %d players" % [streams.size(), bake_ms, players.size()])


func _player(k: String, bus: String) -> void:
	var p := AudioStreamPlayer.new()
	p.name = "Snd_" + k
	p.stream = streams[k]
	p.bus = bus
	p.volume_db = -80.0
	add_child(p)
	players[k] = p


func _player3d(k: String, stream_name: String, pos: Vector3, unit_size: float, max_dist: float, base_db: float) -> void:
	var p := AudioStreamPlayer3D.new()
	p.name = "Snd_" + k
	p.stream = streams[stream_name]
	p.bus = AMBIENCE_BUS
	p.unit_size = unit_size
	p.max_distance = max_dist
	p.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
	p.doppler_tracking = AudioStreamPlayer3D.DOPPLER_TRACKING_DISABLED
	p.panning_strength = 0.8
	p.volume_db = -80.0
	p.set_meta("base_db", base_db)
	add_child(p)
	p.global_position = pos
	players[k] = p


# ----------------------------------------------------------------- settings ---

static func load_settings() -> void:
	if _settings_loaded:
		return
	_settings_loaded = true
	var cfg := ConfigFile.new()
	if cfg.load(SETTINGS_PATH) == OK:
		master_volume = clampf(float(cfg.get_value("audio", "master", 1.0)), 0.0, 1.0)
		ambience_volume = clampf(float(cfg.get_value("audio", "ambience", 1.0)), 0.0, 1.0)


## Set and persist the volumes (only the [audio] section is touched).
static func set_volumes(master: float, ambience: float, save := true) -> void:
	master_volume = clampf(master, 0.0, 1.0)
	ambience_volume = clampf(ambience, 0.0, 1.0)
	_settings_loaded = true
	apply_volumes()
	if save:
		var cfg := ConfigFile.new()
		cfg.load(SETTINGS_PATH)  # keep every other section as it is
		cfg.set_value("audio", "master", master_volume)
		cfg.set_value("audio", "ambience", ambience_volume)
		cfg.save(SETTINGS_PATH)


static func apply_volumes() -> void:
	_ensure_bus()
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(master_volume, 1.0e-4)))
	AudioServer.set_bus_mute(0, master_volume <= 0.001)
	var i := AudioServer.get_bus_index(AMBIENCE_BUS)
	AudioServer.set_bus_volume_db(i, linear_to_db(maxf(ambience_volume, 1.0e-4)))
	AudioServer.set_bus_mute(i, ambience_volume <= 0.001)


static func _ensure_bus() -> void:
	if AudioServer.get_bus_index(AMBIENCE_BUS) >= 0:
		return
	AudioServer.add_bus()
	var i := AudioServer.bus_count - 1
	AudioServer.set_bus_name(i, AMBIENCE_BUS)
	AudioServer.set_bus_send(i, "Master")


# ------------------------------------------------------------------ baking ---

func _bake_all() -> void:
	var t0 := Time.get_ticks_usec()
	var b := SoundBaker.new()
	_baked = {
		"wind": b.wind(), "buffet": b.buffet(), "horn": b.horn(), "chirp": b.chirp(),
		"thud": b.thud(), "roll_runway": b.roll(false), "roll_grass": b.roll(true),
		"flaps": b.flap_motor(), "surf": b.surf(), "birds": b.birds(), "insects": b.insects(),
		"party": b.party(), "gulls": b.gulls(), "falls": b.falls(),
	}
	bake_ms = (Time.get_ticks_usec() - t0) / 1000.0
