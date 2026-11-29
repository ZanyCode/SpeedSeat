extends Node
## Streams the aircraft's motion to the SpeedSeat backend.
##
## The backend already understands F1 game telemetry, so we send an F1 25-shaped motion
## packet (29-byte header + 22 x 60-byte CarMotionData, little endian) to UDP 20777. The
## backend reads gForceLongitudinal / gForceLateral of the player car and tilts the seat.
## packetFormat is set to FLIGHT_PACKET_FORMAT (>= 2023 => parsed with the F1 25 layout)
## so the SpeedSeat UI can show "SpeedSeat Flight" instead of an F1 game.
##
## A car tilts the seat in the opposite direction of the turn (to push you outward),
## an aircraft should rather show its attitude. We therefore send "car-equivalent"
## accelerations: nose up = accelerating car (seat tilts back), right bank = car turning
## left (seat lowers its right side). All gains/signs are in user://settings.cfg.
##
## Default gains, checked against the backend defaults (front multiplier 0.07, side 0.34,
## caps 1.0; see tests/test_telemetry.gd): a 30 deg coordinated bank gives ~53 % side tilt,
## 45 deg ~72 %; a 10 deg climb ~36 % front tilt, 15 deg ~55 %, the take-off roll ~9 %;
## the front axis only saturates beyond ~28 deg pitch (hard pull-ups). Level cruise sits
## at ~5 % (1.5 deg nose-up), so the seat is not constantly tilted.
##
## Pausing, crashing and resetting never jump the seat: the cues fade to neutral (and back
## in) over FADE_TIME while packets keep streaming at the normal rate.

const FLIGHT_PACKET_FORMAT := 2172   ## "Cessna 172" — any value >= 2023 uses the F1 25 layout
const HEADER_SIZE := 29
const CAR_MOTION_SIZE := 60
const NUM_CARS := 22
const SETTINGS_PATH := "user://settings.cfg"
## Bumped when the default gains change: a settings file that still holds the defaults of
## an older version gets the new ones (values the user changed are kept).
const SETTINGS_VERSION := 3
const OLD_DEFAULT_GAINS := {"pitch_gain": 20.0, "roll_gain": 3.0,
	"longitudinal_force_gain": 3.0, "lateral_force_gain": 3.0}
const FADE_TIME := 1.0              ## s, fade to / from neutral (pause, crash, reset)
const TELEPORT_DISTANCE := 50.0     ## m in one tick = reset / teleport: fade in from neutral

var enabled := true
var host := "127.0.0.1"
var port := 20777
var rate_hz := 60.0
## Attitude cues (per unit sin(angle)) and specific-force cues (per g).
var pitch_gain := 25.0
var roll_gain := 3.0
var longitudinal_force_gain := 5.0
var lateral_force_gain := 3.0
var pitch_sign := 1.0
var roll_sign := 1.0

var _udp := PacketPeerUDP.new()
var _packet := PackedByteArray()
var _accum := 0.0
var _frame := 0
var _session_uid := 0
var _session_time := 0.0
var _last_send_ok := false
var _aircraft: Node = null
## Cross-fade of the sent cues: from `_from` (what was being sent when something changed)
## to the target (live cues, or neutral while paused / crashed) with a smoothstep.
var _fade := 1.0
var _from := Vector2.ZERO
var _live_state := true
var _out := Vector2.ZERO
var _last_pos := Vector3.INF

## Values of the last packet, for the HUD / tests.
var last_longitudinal := 0.0
var last_lateral := 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_load_settings()
	_packet.resize(HEADER_SIZE + CAR_MOTION_SIZE * NUM_CARS)
	_session_uid = randi() << 32 | randi()
	_udp.set_dest_address(host, port)


func is_sending() -> bool:
	return enabled and _last_send_ok and _aircraft != null


func _load_settings() -> void:
	var cfg := ConfigFile.new()
	var err := cfg.load(SETTINGS_PATH)
	if err != OK:
		_write_default_settings(cfg)
		return
	var ver := int(cfg.get_value("telemetry", "settings_version", 1))
	if ver < SETTINGS_VERSION:
		# v3 flipped the lateral sign to F1's (see compute_live_cues). invert_roll = true was
		# the workaround for the old sign, so it becomes false; false keeps the new default.
		if ver < 3 and bool(cfg.get_value("telemetry", "invert_roll", false)):
			cfg.set_value("telemetry", "invert_roll", false)
		for k: String in OLD_DEFAULT_GAINS:
			if is_equal_approx(float(cfg.get_value("telemetry", k, OLD_DEFAULT_GAINS[k])), OLD_DEFAULT_GAINS[k]):
				cfg.set_value("telemetry", k, get(k))
		cfg.set_value("telemetry", "settings_version", SETTINGS_VERSION)
		cfg.save(SETTINGS_PATH)
	enabled = cfg.get_value("telemetry", "enabled", enabled)
	host = cfg.get_value("telemetry", "host", host)
	port = cfg.get_value("telemetry", "port", port)
	rate_hz = clampf(float(cfg.get_value("telemetry", "rate_hz", rate_hz)), 10.0, 120.0)
	pitch_gain = cfg.get_value("telemetry", "pitch_gain", pitch_gain)
	roll_gain = cfg.get_value("telemetry", "roll_gain", roll_gain)
	longitudinal_force_gain = cfg.get_value("telemetry", "longitudinal_force_gain", longitudinal_force_gain)
	lateral_force_gain = cfg.get_value("telemetry", "lateral_force_gain", lateral_force_gain)
	pitch_sign = -1.0 if cfg.get_value("telemetry", "invert_pitch", false) else 1.0
	roll_sign = -1.0 if cfg.get_value("telemetry", "invert_roll", false) else 1.0


func _write_default_settings(cfg: ConfigFile) -> void:
	cfg.set_value("telemetry", "settings_version", SETTINGS_VERSION)
	cfg.set_value("telemetry", "enabled", enabled)
	cfg.set_value("telemetry", "host", host)
	cfg.set_value("telemetry", "port", port)
	cfg.set_value("telemetry", "rate_hz", rate_hz)
	cfg.set_value("telemetry", "pitch_gain", pitch_gain)
	cfg.set_value("telemetry", "roll_gain", roll_gain)
	cfg.set_value("telemetry", "longitudinal_force_gain", longitudinal_force_gain)
	cfg.set_value("telemetry", "lateral_force_gain", lateral_force_gain)
	cfg.set_value("telemetry", "invert_pitch", false)
	cfg.set_value("telemetry", "invert_roll", false)
	cfg.save(SETTINGS_PATH)


func _physics_process(delta: float) -> void:
	if not enabled:
		return
	if _aircraft == null or not is_instance_valid(_aircraft):
		_aircraft = get_tree().root.get_node_or_null("Main/Aircraft")
		if _aircraft == null:
			return
	# Paused / crashed: keep streaming (the backend and seat see a steady stream) but fade
	# the cues to neutral instead of jumping.
	_session_time += delta
	update_blend(_aircraft, delta)
	_accum += delta
	var interval := 1.0 / rate_hz
	if _accum < interval:
		return
	_accum = fmod(_accum, interval)
	send_motion(_aircraft)


## Advance the cross-fade. Pausing / crashing fades to neutral, resuming fades back in,
## and a jump in position (first frame, reset) fades from the old cues to the new ones,
## so the seat never jumps. Public for tests.
func update_blend(ac: Node, delta: float) -> void:
	var live := not bool(ac.get("crashed")) and not (is_inside_tree() and get_tree().paused)
	var jumped := false
	if ac is Node3D:
		var pos := (ac as Node3D).global_position
		jumped = _last_pos == Vector3.INF or pos.distance_to(_last_pos) > TELEPORT_DISTANCE
		_last_pos = pos
	if jumped or live != _live_state:
		_from = _out
		_fade = 0.0
		_live_state = live
	_fade = minf(_fade + delta / FADE_TIME, 1.0)


## Car-equivalent cues as sent (cross-faded, see update_blend). Public for tests.
func compute_cues(ac: Node) -> Vector2:
	var target := compute_live_cues(ac) if _live_state else Vector2.ZERO
	_out = _from.lerp(target, smoothstep(0.0, 1.0, _fade))
	return _out


## Car-equivalent cues from the aircraft state, without the fade.
func compute_live_cues(ac: Node) -> Vector2:
	var accel: Vector3 = ac.get("accel_body_g") if ac.get("accel_body_g") != null else Vector3.UP
	var pitch := deg_to_rad(float(ac.get("pitch_deg")))
	var roll := deg_to_rad(float(ac.get("roll_deg")))
	# Body z points backwards: a forward push on the pilot (accelerating) is -z.
	var longitudinal := (-accel.z * longitudinal_force_gain + sin(pitch) * pitch_gain) * pitch_sign
	# Same sign as F1's gForceLateral, so the backend's side-tilt setting that is right for F1
	# (on the owner's seat: "Reverse" on) is right here too: a right bank lowers the right side.
	var lateral := (sin(roll) * roll_gain - accel.x * lateral_force_gain) * roll_sign
	return Vector2(lateral, longitudinal)


func send_motion(ac: Node3D) -> void:
	var cues := compute_cues(ac)
	last_lateral = cues.x
	last_longitudinal = cues.y
	var accel: Vector3 = ac.get("accel_body_g") if ac.get("accel_body_g") != null else Vector3.UP
	var vel: Vector3 = ac.get("velocity") if ac.get("velocity") != null else Vector3.ZERO
	var b := ac.global_transform.basis
	var fwd := -b.z
	var right := b.x
	_frame += 1

	var p := _packet
	p.fill(0)
	# --- header (29 bytes) ---
	p.encode_u16(0, FLIGHT_PACKET_FORMAT)
	p.encode_u8(2, 25)       # gameYear
	p.encode_u8(3, 1)        # gameMajorVersion
	p.encode_u8(4, 0)        # gameMinorVersion
	p.encode_u8(5, 1)        # packetVersion
	p.encode_u8(6, 0)        # packetId: MOTION
	p.encode_u64(7, _session_uid)
	p.encode_float(15, _session_time)
	p.encode_u32(19, _frame)
	p.encode_u32(23, _frame)
	p.encode_u8(27, 0)       # playerCarIndex
	p.encode_u8(28, 255)     # secondaryPlayerCarIndex
	# --- car 0 motion (60 bytes) ---
	var o := HEADER_SIZE
	p.encode_float(o + 0, ac.global_position.x)
	p.encode_float(o + 4, ac.global_position.y)
	p.encode_float(o + 8, ac.global_position.z)
	p.encode_float(o + 12, vel.x)
	p.encode_float(o + 16, vel.y)
	p.encode_float(o + 20, vel.z)
	p.encode_s16(o + 24, int(clampf(fwd.x, -1, 1) * 32767))
	p.encode_s16(o + 26, int(clampf(fwd.y, -1, 1) * 32767))
	p.encode_s16(o + 28, int(clampf(fwd.z, -1, 1) * 32767))
	p.encode_s16(o + 30, int(clampf(right.x, -1, 1) * 32767))
	p.encode_s16(o + 32, int(clampf(right.y, -1, 1) * 32767))
	p.encode_s16(o + 34, int(clampf(right.z, -1, 1) * 32767))
	p.encode_float(o + 36, cues.x)        # gForceLateral
	p.encode_float(o + 40, cues.y)        # gForceLongitudinal
	p.encode_float(o + 44, accel.y)       # gForceVertical
	p.encode_float(o + 48, deg_to_rad(float(ac.get("heading_deg"))))
	p.encode_float(o + 52, deg_to_rad(float(ac.get("pitch_deg"))))
	p.encode_float(o + 56, deg_to_rad(float(ac.get("roll_deg"))))
	_last_send_ok = _udp.put_packet(p) == OK
