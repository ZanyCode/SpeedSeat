class_name Aircraft
extends Node3D
## Cessna 172S flight model: a 6-DOF rigid body with its own fixed-step integration.
##
## Body axes are Godot's local axes: x = right, y = up, z = back (forward is -z).
## The aerodynamics are written with the classic stability-derivative model (CL, CD, CY,
## Cl, Cm, Cn) in the conventional aircraft frame (p = roll right, q = pitch up,
## r = yaw right) and converted to Godot body torque at the end (see `_torque_from_lmn`).
##
## The node origin is the centre of gravity. Ground contact uses Island.height_at() /
## Island.surface_at() (loaded dynamically, so the aircraft also works without the island:
## then the ground is a flat runway at AirportLayout.RUNWAY_ELEVATION).
##
## Public state (read by CessnaModel, CameraRig, HUD, Telemetry) follows ARCHITECTURE.md.

# ------------------------------------------------------------------ geometry ---
## Tyre contact points (body axes, metres) with the struts fully extended. The model
## engineer places the wheels so that their bottoms touch these points.
## Parked, the struts compress ~6-8 cm, so the CG sits ~1.13 m above the ground.
const GEAR_NOSE := Vector3(0.0, -1.2, -1.6)
const GEAR_MAIN_L := Vector3(-1.25, -1.2, 0.35)
const GEAR_MAIN_R := Vector3(1.25, -1.2, 0.35)
const GEAR_WHEEL_RADIUS := 0.20          ## visual hint for the model (contact = wheel bottom)
## Pilot eye point (left seat) for the cockpit camera; same value as the visual model's
## ModelIds.EYE_POINT (the camera rig prefers the model's constant when it exists).
const EYE_POINT := Vector3(-0.28, 0.43, -0.42)  # keep in sync with model_ids.EYE_POINT
## Tail tie-down / skid: touches the ground at ~12 deg nose-up on the mains (tail strike).
const TAIL_SKID := Vector3(0.0, 0.04, 5.0)  # fuselage underside at the tail (matches the model)
## Points that must never touch anything (crash): prop tip (bottom), wing tips, nose, roof, fin.
const PROP_CENTER := Vector3(0.0, -0.02, -2.36)
const PROP_RADIUS := 0.965
const CRASH_POINTS: Array[Vector3] = [
	Vector3(0.0, -0.985, -2.36),  # prop tip at the bottom (0.2 m ground clearance)
	Vector3(0.0, -0.02, -2.5),    # spinner / nose
	Vector3(-5.5, 1.07, 0.65),    # left wing tip
	Vector3(5.5, 1.07, 0.65),     # right wing tip
	Vector3(0.0, 1.07, -0.2),     # cabin roof / wing centre
	Vector3(0.0, 1.5, 5.2),       # top of the fin
	Vector3(-1.72, 0.12, 5.0),      # left stabiliser tip
	Vector3(1.72, 0.12, 5.0),      # right stabiliser tip
]

# ------------------------------------------------------------ mass & inertia ---
const MASS := 1000.0                       ## kg
## Principal moments of inertia in Godot body axes: x = pitch (Iyy), y = yaw (Izz),
## z = roll (Ixx).
const INERTIA := Vector3(1825.0, 2667.0, 1285.0)
const G := 9.80665

# ------------------------------------------------------------ aerodynamics ---
const WING_AREA := 16.2
const WING_SPAN := 11.0
const WING_MAC := 1.5
const WING_HEIGHT := 1.0                   ## wing above the CG (ground effect)
const RHO0 := 1.225

const CL0 := 0.25                          ## at alpha 0 (fuselage reference), incidence + camber
const CL_ALPHA := 0.0855                   ## per degree (4.9 / rad, AR 7.5)
const STALL_AOA_CLEAN := 16.0              ## deg
const STALL_AOA_FLAP_DROP := 4.7           ## deg less stall AoA at full flaps
const STALL_AOA_NEG := -13.0
const POST_STALL_SLOPE := 0.035            ## CL lost per degree beyond the stall
const CL_FLAPS := 0.9                      ## CL added at 30 deg flaps (0.3 per notch)
const CL_ELEVATOR := -0.05                 ## lift change from elevator (+ = nose up input)
const CD0 := 0.0275                        ## parasitic drag incl. fixed gear
const K_INDUCED := 0.0609                  ## 1 / (pi * AR * e), e = 0.70
const CD_FLAPS_LIN := 0.02
const CD_FLAPS_QUAD := 0.05
const CD_SEPARATED := 1.25                 ## flat-plate drag added once the wing is stalled
const CY_BETA := -0.45
const CY_RUDDER := -0.08

const CL_BETA := -0.09                     ## dihedral effect (roll)
const CL_P := -0.47                        ## roll damping
const CL_R := 0.10
const CL_AILERON := 0.05
const CL_RUDDER := 0.004

const CM0 := 0.035                         ## hands-off trim at ~2 deg AoA (~95 kt)
const CM_ALPHA := -1.0                     ## per rad, static pitch stability
const CM_Q := -15.0                        ## pitch damping
const CM_ELEVATOR := 0.33
const CM_TRIM := 0.12
const CM_FLAPS := -0.03

const CN_BETA := 0.065                     ## weathercock stability
const CN_R := -0.13                        ## yaw damping
const CN_P := -0.03
const CN_RUDDER := 0.035
const CN_AILERON := -0.006                 ## adverse yaw

# ------------------------------------------------------------------ engine ---
## Lycoming IO-360 180 hp + fixed-pitch prop. Full-throttle thrust vs. forward airspeed
## (m/s): T = T0 - T1 * u - T2 * u^2  (2300 N static, ~1850 N at Vy, ~1400 N at 124 kt).
const THRUST_STATIC := 2300.0
const THRUST_K1 := 8.51
const THRUST_K2 := 0.0877
const IDLE_POWER := 0.06                   ## power fraction at closed throttle
const WINDMILL_DRAG := 0.38                ## prop drag (N per (m/s)^2) at idle, glide ~9:1
const ENGINE_LAG := 0.35                   ## s, power spool time constant
const PROP_DISK_AREA := 2.85               ## m^2 (prop wash over the tail)
const PROP_WASH := 0.25
const P_FACTOR := 0.03                     ## left yaw (N m per N of thrust)
const TORQUE_ROLL := 0.035                 ## left roll (N m per N of thrust)
const RPM_IDLE := 600.0

# ------------------------------------------------------------------ ground ---
const MAIN_SPRING := 50000.0               ## N/m
const MAIN_DAMPER := 5500.0                ## N s/m
const NOSE_SPRING := 30000.0
const NOSE_DAMPER := 2600.0
const TAIL_SPRING := 80000.0
const TAIL_DAMPER := 6000.0
const MAX_STRUT_TRAVEL := 0.40             ## more than this = gear collapse
const NOSE_STEER_MAX := 15.0               ## deg at taxi speed
const NOSE_STEER_FADE := 35.0              ## m/s at which steering is reduced to 30 %
const CRASH_SINK_RATE := 4.3               ## m/s (~850 fpm) at the moment of touchdown
const CRASH_SINK_TAIL := 3.0
## Per surface: rolling resistance, braking friction, lateral friction, bump amplitude (m).
## Contact points: [body point, spring, damper, index] (index 3 = tail skid).
const CONTACTS := [
	[GEAR_NOSE, NOSE_SPRING, NOSE_DAMPER, 0],
	[GEAR_MAIN_L, MAIN_SPRING, MAIN_DAMPER, 1],
	[GEAR_MAIN_R, MAIN_SPRING, MAIN_DAMPER, 2],
	[TAIL_SKID, TAIL_SPRING, TAIL_DAMPER, 3],
]
const SURFACE_RUNWAY := [0.02, 0.55, 0.80, 0.0]
const SURFACE_GRASS := [0.05, 0.40, 0.60, 0.025]
const SURFACE_SAND := [0.12, 0.30, 0.45, 0.03]
const SURFACE_ROCK := [0.04, 0.45, 0.60, 0.05]

# ------------------------------------------------------------------- world ---
## Steady trade wind: from the east at 8 kt (meteorological "from" direction).
const WIND_FROM_DEG := 90.0
const WIND_SPEED_KT := 8.0
const TURBULENCE_MS := 0.7                 ## gust amplitude (m/s) well above the ground
const PHYSICS_STEP := 1.0 / 120.0
const ACCEL_FILTER_HZ := 10.0
const MS_TO_KT := 1.943844
const M_TO_FT := 3.280840

# ------------------------------------------------- public state (contract) ---
var velocity := Vector3.ZERO               ## world m/s
var angular_velocity := Vector3.ZERO       ## world rad/s
var accel_body_g := Vector3(0.0, 1.0, 0.0) ## specific force, body axes, g
var airspeed_kt := 0.0                     ## indicated
var true_airspeed := 0.0                   ## m/s
var ground_speed_kt := 0.0
var altitude_ft := 0.0
var altitude_agl_ft := 0.0
var vertical_speed_fpm := 0.0
var heading_deg := 0.0
var pitch_deg := 0.0
var roll_deg := 0.0
var aoa_deg := 0.0
var sideslip_deg := 0.0
var rpm := 0.0
var throttle := 0.0
var elevator := 0.0
var aileron := 0.0
var rudder := 0.0
var flaps := 0.0
var flaps_notch := 0                       ## 0..3 selected detent (0/10/20/30 deg)
var brake := 0.0
var parking_brake := false
var trim := 0.0                            ## -1..1 elevator trim (+ = nose up)
var nose_steer_deg := 0.0
var on_ground := false
var crashed := false
var crash_reason := ""
var stall_warning := false
var autopilot := false
var wheel_compression := PackedFloat32Array([0.0, 0.0, 0.0])  ## nose, left, right (m)
var wheel_surface := PackedInt32Array([4, 4, 4])

# ------------------------------------------------------------ configuration ---
## false = commands come from the cmd_* variables (tests) instead of the Controls autoload.
var use_controls := true
var wind_world := wind_from(WIND_FROM_DEG, WIND_SPEED_KT)
var turbulence_enabled := true
## Test hook: when not NAN the ground is a flat runway at this height.
var flat_ground_height := NAN

## Raw commands (set by `_read_controls`, the autopilot or tests).
var cmd_elevator := 0.0
var cmd_aileron := 0.0
var cmd_rudder := 0.0
var cmd_throttle := 0.0
var cmd_brake := 0.0
var cmd_trim_rate := 0.0

# ------------------------------------------------------------------ private ---
var _island: Script = null
var _surface_ids := {}                     ## Island.Surface name -> int
var _engine_power := IDLE_POWER
var _thrust := 0.0
var _sim_time := 0.0
var _accel_f1 := Vector3(0.0, 1.0, 0.0)
var _accel_f2 := Vector3(0.0, 1.0, 0.0)
var _wheel_contact: Array[bool] = [false, false, false, false]
var _surface_cache_pos: Array[Vector2] = [Vector2.INF, Vector2.INF, Vector2.INF, Vector2.INF]
var _surface_cache: Array[int] = [4, 4, 4, 4]
var _ap_alt := 300.0
var _ap_pitch_i := 0.0
var _ap_pitch_bias := 3.0
var _ap_heading := 90.0
var _stall_aoa := STALL_AOA_CLEAN


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a == "--autopilot":
			autopilot = true
	reset_to_spawn()
	if DisplayServer.get_name() != "headless":
		_setup_sound()


# ------------------------------------------------------------- engine sound ---
## Procedural engine sound: firing pulses of a 4-cylinder (2 per revolution) with a few
## soft harmonics, low-passed, plus wind noise that grows with airspeed.
const SOUND_RATE := 22050.0
var _snd_player: AudioStreamPlayer
var _snd_playback: AudioStreamGeneratorPlayback
var _snd_phase := 0.0
var _snd_lp := 0.0
var _snd_wind := 0.0
var _snd_seed := 12345


func _setup_sound() -> void:
	var gen := AudioStreamGenerator.new()
	gen.mix_rate = SOUND_RATE
	gen.buffer_length = 0.15
	_snd_player = AudioStreamPlayer.new()
	_snd_player.name = "EngineSound"
	_snd_player.stream = gen
	_snd_player.volume_db = -8.0
	add_child(_snd_player)
	_snd_player.play()
	_snd_playback = _snd_player.get_stream_playback() as AudioStreamGeneratorPlayback


func _exit_tree() -> void:
	# Drop the generator playback reference, otherwise it is reported as leaked at exit.
	if _snd_player:
		_snd_player.stop()
	_snd_playback = null


func _process(_delta: float) -> void:
	if _snd_playback == null:
		return
	var frames := _snd_playback.get_frames_available()
	if frames <= 0:
		return
	var f0 := rpm / 60.0 * 2.0                         # firing frequency (Hz)
	var load_amp := 0.0 if crashed else 0.25 + 0.55 * _engine_power
	var wind_amp := clampf(true_airspeed / 70.0, 0.0, 1.0) * 0.35
	var dphi := TAU * f0 / SOUND_RATE
	var lp_k := 0.18
	for i in frames:
		_snd_phase = fmod(_snd_phase + dphi, TAU * 4.0)
		var ph := _snd_phase
		# Soft "thump" per firing plus a sub-harmonic per revolution for some rumble.
		var v := 0.55 * sin(ph) + 0.25 * sin(2.0 * ph + 0.4) + 0.12 * sin(3.0 * ph + 1.1) \
			+ 0.18 * sin(ph * 0.5) + 0.08 * sin(ph * 0.25)
		_snd_seed = (_snd_seed * 1103515245 + 12345) & 0x7fffffff
		var noise := float(_snd_seed) / float(0x7fffffff) * 2.0 - 1.0
		_snd_lp += (v * load_amp + noise * 0.05 * load_amp - _snd_lp) * lp_k
		_snd_wind += (noise - _snd_wind) * 0.04
		var out := clampf(_snd_lp * 0.5 + _snd_wind * wind_amp, -1.0, 1.0)
		_snd_playback.push_frame(Vector2(out, out))


## Wind velocity vector (world, m/s) for a meteorological "from" direction.
static func wind_from(from_deg: float, speed_kt: float) -> Vector3:
	var r := deg_to_rad(from_deg)
	var towards_source := Vector3(sin(r), 0.0, -cos(r))
	return -towards_source * speed_kt / MS_TO_KT


func _load_island() -> void:
	const PATH := "res://scripts/world/island.gd"
	if _island != null or not ResourceLoader.exists(PATH):
		return
	var s: Script = load(PATH)
	if s == null:
		return
	var consts: Dictionary = s.get_script_constant_map()
	if not consts.has("Surface") or not s.has_method("height_at"):
		return
	_island = s
	_surface_ids = consts["Surface"]


# ------------------------------------------------------------- public API ---

## Put the aircraft at the runway 09 threshold, engine idle, everything reset.
func reset_to_spawn() -> void:
	_load_island()
	var p := AirportLayout.spawn_position()
	p.y = ground_height(p.x, p.z) - GEAR_NOSE.y - 0.065
	_reset_common(Transform3D(AirportLayout.spawn_basis(), p))
	on_ground = true
	for i in 3:
		_wheel_contact[i] = true
	_set_controls_throttle(0.0)


## Start in flight: level, wings level, heading 090 over the airport, trimmed for
## level flight at `speed_kt` (indicated) with a matching power setting.
func start_airborne(alt_m: float, speed_kt: float) -> void:
	_load_island()
	var p := AirportLayout.RUNWAY_CENTER + Vector3(-700.0, 0.0, 0.0)
	p.y = maxf(alt_m, ground_height(p.x, p.z) + 60.0)
	var rho := air_density(p.y)
	var v_ias := speed_kt / MS_TO_KT
	var v_tas := v_ias * sqrt(RHO0 / rho)
	var cl := MASS * G / (0.5 * RHO0 * v_ias * v_ias * WING_AREA)
	var alpha_deg := (cl - CL0) / CL_ALPHA
	var bs := AirportLayout.spawn_basis() * Basis(Vector3.RIGHT, deg_to_rad(alpha_deg))
	_reset_common(Transform3D(bs, p))
	velocity = (AirportLayout.spawn_basis() * Vector3.FORWARD) * v_tas
	trim = clampf(-(CM0 + CM_ALPHA * sin(deg_to_rad(alpha_deg))) / CM_TRIM, -1.0, 1.0)
	var power := 0.62 if speed_kt <= 110.0 else 0.8
	cmd_throttle = power
	throttle = power
	_engine_power = IDLE_POWER + (1.0 - IDLE_POWER) * power
	rpm = 2400.0
	_set_controls_throttle(power)
	_ap_alt = p.y
	on_ground = false
	_update_outputs()


func _reset_common(xf: Transform3D) -> void:
	_load_island()
	transform = xf
	velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	crashed = false
	crash_reason = ""
	flaps = 0.0
	flaps_notch = 0
	elevator = 0.0
	aileron = 0.0
	rudder = 0.0
	brake = 0.0
	parking_brake = false
	trim = 0.0
	throttle = 0.0
	cmd_throttle = 0.0
	cmd_elevator = 0.0
	cmd_aileron = 0.0
	cmd_rudder = 0.0
	cmd_brake = 0.0
	_engine_power = IDLE_POWER
	rpm = RPM_IDLE
	_ap_pitch_i = 0.0
	_ap_pitch_bias = 3.0
	_ap_alt = xf.origin.y
	var f := -xf.basis.z
	_ap_heading = fposmod(rad_to_deg(atan2(f.x, -f.z)), 360.0)
	_accel_f1 = Vector3(0.0, 1.0, 0.0)
	_accel_f2 = _accel_f1
	accel_body_g = _accel_f1
	for i in 4:
		_wheel_contact[i] = false
		_surface_cache_pos[i] = Vector2.INF
	_update_outputs()


## Terrain height under (x, z) without bumps.
func ground_height(x: float, z: float) -> float:
	if not is_nan(flat_ground_height):
		return flat_ground_height
	if _island != null:
		return _island.call("height_at", x, z)
	return AirportLayout.RUNWAY_ELEVATION


## Surface type as an Island.Surface value (RUNWAY = 4 when there is no island).
func surface_type(x: float, z: float) -> int:
	if _island == null or not is_nan(flat_ground_height):
		return int(_surface_ids.get("RUNWAY", 4))
	return _island.call("surface_at", x, z)


## ISA air density (kg/m^3) at an altitude in metres.
static func air_density(alt_m: float) -> float:
	return RHO0 * pow(maxf(1.0 - 2.25577e-5 * alt_m, 0.1), 4.2559)


## Current stall angle of attack (deg) for the actual flap position.
func stall_aoa() -> float:
	return _stall_aoa


# ------------------------------------------------------------ main loop ---

func _physics_process(delta: float) -> void:
	if use_controls:
		_read_controls(delta)
	if autopilot:
		_run_autopilot(delta)
	step(delta)


## Advance the simulation by `dt` seconds in fixed sub-steps of at most 1/120 s, so the
## result is the same at 60 and 120 Hz physics ticks.
func step(dt: float) -> void:
	if crashed:
		velocity = Vector3.ZERO
		angular_velocity = Vector3.ZERO
		_update_outputs()
		return
	var n := maxi(1, ceili(dt / PHYSICS_STEP - 1e-4))
	var h := dt / n
	for i in n:
		_integrate(h)
		if crashed:
			break
	_update_outputs()


func _read_controls(delta: float) -> void:
	var c := get_node_or_null("/root/Controls")
	if c == null:
		return
	var stick_pitch: float = c.axis("pitch")
	var stick_roll: float = c.axis("roll")
	cmd_elevator = stick_pitch
	cmd_aileron = stick_roll
	cmd_rudder = c.axis("yaw")
	if c.has_method("auto_rudder_active") and c.auto_rudder_active():
		cmd_rudder = clampf(cmd_rudder + auto_rudder(stick_roll), -1.0, 1.0)
	cmd_throttle = c.axis("throttle")
	cmd_brake = c.axis("brake")
	cmd_trim_rate = c.axis("trim")
	if autopilot and (absf(stick_pitch) > 0.3 or absf(stick_roll) > 0.3):
		autopilot = false   # pilot takes over
	if c.pressed("flaps_down"):
		flaps_notch = mini(flaps_notch + 1, 3)
	if c.pressed("flaps_up"):
		flaps_notch = maxi(flaps_notch - 1, 0)
	if c.pressed("parking_brake"):
		parking_brake = not parking_brake
	if c.pressed("reset"):
		reset_to_spawn()
	trim = clampf(trim + cmd_trim_rate * 0.25 * delta, -1.0, 1.0)


## Automatic rudder for controllers without rudder pedals (racing wheels): on the ground
## the wheel steers the nose wheel; in the air the rudder follows the ailerons (adverse
## yaw) and centres the slip ball, like a simple turn coordinator. Blends over 35-55 kt.
## `roll_input` is the pilot's roll command (-1..1). Public for tests.
func auto_rudder(roll_input: float) -> float:
	var air := 0.0 if on_ground else clampf((airspeed_kt - 35.0) / 20.0, 0.0, 1.0)
	var steer := roll_input
	var coord := 0.25 * aileron + 0.06 * sideslip_deg
	return clampf(lerpf(steer, coord, air), -1.0, 1.0)


func _set_controls_throttle(v: float) -> void:
	if not is_inside_tree():
		return
	var c := get_node_or_null("/root/Controls")
	if c and c.has_method("set_throttle"):
		c.set_throttle(v)
	if c and c.has_method("centre_elevator"):
		c.centre_elevator()   # a sticky (paddle) elevator starts neutral after a reset


## Unattended flight helper (main.gd `--autopilot`): wings level on the heading it was
## engaged on, pitch around 3 deg trimmed slowly to hold the engage altitude, 75 % power.
## From the runway it takes off at full power and climbs 150 m first.
func _run_autopilot(dt: float = PHYSICS_STEP) -> void:
	var pos := transform.origin
	var bw := transform.basis.transposed() * angular_velocity
	var q := bw.x
	var p := -bw.z
	var alt_err := _ap_alt - pos.y
	var target_pitch: float
	if on_ground or altitude_agl_ft < 150.0:
		target_pitch = 8.0 if airspeed_kt > 55.0 else 0.0
		cmd_throttle = 1.0
		_ap_alt = maxf(_ap_alt, pos.y + 150.0)
	else:
		cmd_throttle = 0.75
		# Slow integrator finds the pitch that holds the altitude (starts at ~3 deg).
		_ap_pitch_bias = clampf(_ap_pitch_bias + alt_err * 0.01 * dt, -4.0, 8.0)
		target_pitch = clampf(_ap_pitch_bias + alt_err * 0.04 - velocity.y * 0.8, -5.0, 10.0)
	var err := target_pitch - pitch_deg
	_ap_pitch_i = clampf(_ap_pitch_i + err * dt * 0.05, -0.5, 0.5)
	cmd_elevator = clampf(0.06 * err - 0.4 * q + _ap_pitch_i, -1.0, 1.0)
	var hdg_err := wrapf(_ap_heading - heading_deg, -180.0, 180.0)
	if on_ground:
		cmd_aileron = 0.0
		cmd_rudder = clampf(0.15 * hdg_err, -1.0, 1.0)
	else:
		var target_roll := clampf(hdg_err * 1.5, -15.0, 15.0)
		cmd_aileron = clampf(0.04 * (target_roll - roll_deg) - 0.3 * p, -1.0, 1.0)
		cmd_rudder = 0.0
	cmd_brake = 0.0


# ------------------------------------------------------------ integration ---

func _integrate(h: float) -> void:
	_sim_time += h
	_update_actuators(h)

	var bs := transform.basis
	var bt := bs.transposed()
	var pos := transform.origin
	var rho := air_density(pos.y)

	# ---- air-relative velocity in body axes
	var gh := ground_height(pos.x, pos.z)
	var agl := pos.y - gh
	var wind := wind_world * clampf(0.6 + 0.04 * agl, 0.6, 1.0) + _gust(agl)
	var v_b := bt * (velocity - wind)
	var w_b := bt * angular_velocity
	var spd := v_b.length()
	var u := -v_b.z          # forward
	var v_side := v_b.x      # right
	var w_down := -v_b.y     # down
	var alpha := atan2(w_down, u)
	var beta := asin(clampf(v_side / spd, -1.0, 1.0)) if spd > 0.5 else 0.0
	var p := -w_b.z
	var q := w_b.x
	var r := -w_b.y
	var qbar := 0.5 * rho * spd * spd

	# ---- engine
	var p_cmd := IDLE_POWER + (1.0 - IDLE_POWER) * throttle
	_engine_power += (p_cmd - _engine_power) * (1.0 - exp(-h / ENGINE_LAG))
	var sigma := rho / RHO0
	var uf := maxf(u, 0.0)
	var t_full := maxf(THRUST_STATIC - THRUST_K1 * uf - THRUST_K2 * uf * uf, 0.0)
	var idle_share := pow(1.0 - _engine_power, 3.0)
	_thrust = sigma * (_engine_power * t_full - idle_share * WINDMILL_DRAG * u * absf(u))
	var u_kt := uf * MS_TO_KT
	var rpm_full := minf(2330.0 + 3.0 * u_kt, 3000.0)
	var rpm_target := RPM_IDLE + (rpm_full - RPM_IDLE) * sqrt(_engine_power) + idle_share * 3.0 * u_kt
	rpm += (rpm_target - rpm) * (1.0 - exp(-h / 0.5))

	# ---- aerodynamic coefficients
	var a_deg := rad_to_deg(alpha)
	_stall_aoa = STALL_AOA_CLEAN - STALL_AOA_FLAP_DROP * flaps
	var cl := lift_coefficient(a_deg, flaps) + CL_ELEVATOR * elevator
	var stalled := smoothstep(_stall_aoa, _stall_aoa + 8.0, a_deg) + smoothstep(-STALL_AOA_NEG, -STALL_AOA_NEG + 8.0, -a_deg)
	var hw := maxf(agl + WING_HEIGHT - 1.2, 0.1) / WING_SPAN
	var ground_effect := (16.0 * hw) * (16.0 * hw) / (1.0 + (16.0 * hw) * (16.0 * hw))
	var sa := sin(alpha)
	var cd := CD0 + CD_FLAPS_LIN * flaps + CD_FLAPS_QUAD * flaps * flaps \
		+ K_INDUCED * ground_effect * cl * cl + CD_SEPARATED * sa * sa * minf(stalled, 1.0)
	cd += 0.3 * sin(beta) * sin(beta)  # fuselage side drag in a slip
	var cy := CY_BETA * beta + CY_RUDDER * rudder

	# ---- forces (body axes)
	var force_b := Vector3.ZERO
	if spd > 0.1:
		var v_dir := v_b / spd
		force_b += -v_dir * qbar * WING_AREA * cd
		var v_sym := Vector3(0.0, v_b.y, v_b.z)
		if v_sym.length_squared() > 0.01:
			force_b += Vector3.RIGHT.cross(v_sym.normalized()) * qbar * WING_AREA * cl
		force_b.x += qbar * WING_AREA * cy
	force_b += Vector3(0.0, 0.0, -_thrust)

	# ---- moments (conventional L roll right, M pitch up, N yaw right)
	var q_ctrl := qbar + PROP_WASH * maxf(_thrust, 0.0) / PROP_DISK_AREA
	var damp := 0.25 * rho * spd * WING_AREA   # times (span^2 or chord^2) * derivative * rate
	var cl_p := CL_P * (1.0 - 1.1 * minf(stalled, 1.0))   # roll damping vanishes in a stall
	var roll_m := qbar * WING_AREA * WING_SPAN * (CL_BETA * beta + CL_AILERON * aileron) \
		+ q_ctrl * WING_AREA * WING_SPAN * CL_RUDDER * rudder \
		+ damp * WING_SPAN * WING_SPAN * (cl_p * p + CL_R * r) \
		- TORQUE_ROLL * maxf(_thrust, 0.0)
	var pitch_m := qbar * WING_AREA * WING_MAC * (CM0 + CM_ALPHA * sa + CM_FLAPS * flaps) \
		+ q_ctrl * WING_AREA * WING_MAC * (CM_ELEVATOR * elevator + CM_TRIM * trim) \
		+ damp * WING_MAC * WING_MAC * CM_Q * q
	var yaw_m := qbar * WING_AREA * WING_SPAN * (CN_BETA * sin(beta) + CN_AILERON * aileron) \
		+ q_ctrl * WING_AREA * WING_SPAN * CN_RUDDER * rudder \
		+ damp * WING_SPAN * WING_SPAN * (CN_R * r + CN_P * p) \
		- P_FACTOR * maxf(_thrust, 0.0) * clampf(0.5 + a_deg / 10.0, 0.0, 1.5)
	var torque_b := Vector3(pitch_m, -yaw_m, -roll_m)

	# ---- ground contact
	var gforce := Vector3.ZERO
	var gtorque := Vector3.ZERO
	var any_contact := false
	var near_ground := agl < 12.0 or pos.y < 8.0
	for c: Array in CONTACTS if near_ground else []:
		var idx: int = c[3]
		var lp: Vector3 = c[0]
		var arm := bs * lp
		var wp := pos + arm
		if idx < 3:
			wheel_compression[idx] = 0.0
		var surf := _surface_cached(idx, wp)
		if idx < 3:
			wheel_surface[idx] = surf
		var props := _surface_props(surf)
		var gy := _bumpy_ground(wp, props[3])
		var depth := gy - wp.y
		if wp.y < 0.0 and gy < 0.0:
			_crash("Ditched in the sea")
			return
		if depth <= 0.0:
			_wheel_contact[idx] = false
			continue
		var v_pt := velocity + angular_velocity.cross(arm)
		if not _wheel_contact[idx]:
			var limit := CRASH_SINK_TAIL if idx == 3 else CRASH_SINK_RATE
			if -v_pt.y > limit:
				_crash("Hard landing (%d fpm)" % roundi(-v_pt.y * 196.85))
				return
		_wheel_contact[idx] = true
		if idx < 3:
			any_contact = true
			wheel_compression[idx] = depth
			if depth > MAX_STRUT_TRAVEL:
				_crash("Gear collapsed")
				return
			if surf == int(_surface_ids.get("WATER", 0)) and _island != null and is_nan(flat_ground_height):
				_crash("Wheels in the water")
				return
		var k: float = c[1]
		var cdmp: float = c[2]
		var fn := maxf(k * depth - cdmp * v_pt.y, 0.0)
		# Rolling direction: body forward on the ground plane (nose wheel steered).
		var fwd := -bs.z
		if idx == 0:
			fwd = bs * (Basis(Vector3.UP, -deg_to_rad(nose_steer_deg)) * Vector3.FORWARD)
		fwd = Vector3(fwd.x, 0.0, fwd.z)
		if fwd.length_squared() < 1e-6:
			fwd = Vector3.FORWARD
		fwd = fwd.normalized()
		var side := fwd.cross(Vector3.UP)
		var v_long := v_pt.dot(fwd)
		var v_lat := v_pt.dot(side)
		var mu_roll: float = props[0]
		var mu_brake: float = props[1] * brake if (idx == 1 or idx == 2) else 0.0
		var mu_lat: float = props[2]
		if idx == 3:   # tail skid just scrapes along
			mu_roll = 0.4
			mu_lat = 0.4
		var f_long := -fn * (mu_roll * tanh(v_long / 0.01) + mu_brake * tanh(v_long / 0.05))
		var f_lat := -fn * mu_lat * tanh(v_lat / 0.25)
		var f := Vector3.UP * fn + fwd * f_long + side * f_lat
		gforce += f
		gtorque += arm.cross(f)
	on_ground = any_contact
	if not near_ground:
		for i in 4:
			_wheel_contact[i] = false

	# Airframe strike check (only near the ground: the terrain lookups are not free).
	for cp in CRASH_POINTS if near_ground else []:
		var wp2 := pos + bs * cp
		if wp2.y < ground_height(wp2.x, wp2.z):
			_crash("Struck the ground")
			return
		if wp2.y < 0.0:
			_crash("Ditched in the sea")
			return

	# ---- rigid body integration (semi-implicit Euler)
	var f_world := bs * force_b + gforce
	var acc := f_world / MASS + Vector3(0.0, -G, 0.0)
	velocity += acc * h
	pos += velocity * h

	var tau := torque_b + bt * gtorque
	var iw := INERTIA * w_b
	var w_dot := (tau - w_b.cross(iw)) / INERTIA
	w_b += w_dot * h
	angular_velocity = bs * w_b
	var w_len := angular_velocity.length()
	if w_len > 1e-9:
		bs = Basis(angular_velocity / w_len, w_len * h) * bs
	transform = Transform3D(bs.orthonormalized(), pos)

	# ---- specific force for the motion seat: two cascaded 10 Hz low-pass stages
	var sf := bt * (f_world / MASS) / G
	var k_f := 1.0 - exp(-h * TAU * ACCEL_FILTER_HZ)
	_accel_f1 += (sf - _accel_f1) * k_f
	_accel_f2 += (_accel_f1 - _accel_f2) * k_f

	if not (is_finite(pos.x) and is_finite(pos.y) and is_finite(velocity.length())):
		_crash("Numerical failure")


## Total lift coefficient vs. angle of attack (deg) for the flap fraction 0..1.
## Linear up to the stall, then a gentle drop that blends into flat-plate behaviour.
static func lift_coefficient(a_deg: float, flap: float) -> float:
	var stall := STALL_AOA_CLEAN - STALL_AOA_FLAP_DROP * flap
	var base := CL0 + CL_FLAPS * flap
	var flat := 1.05 * sin(2.0 * deg_to_rad(a_deg))
	if a_deg > stall:
		var clmax := base + CL_ALPHA * stall
		return maxf(clmax - POST_STALL_SLOPE * (a_deg - stall), flat)
	if a_deg < STALL_AOA_NEG:
		var clmin := base + CL_ALPHA * STALL_AOA_NEG
		return minf(clmin + POST_STALL_SLOPE * (STALL_AOA_NEG - a_deg), flat)
	return base + CL_ALPHA * a_deg


func _update_actuators(h: float) -> void:
	elevator = move_toward(elevator, clampf(cmd_elevator, -1.0, 1.0), 6.0 * h)
	aileron = move_toward(aileron, clampf(cmd_aileron, -1.0, 1.0), 6.0 * h)
	rudder = move_toward(rudder, clampf(cmd_rudder, -1.0, 1.0), 5.0 * h)
	throttle = move_toward(throttle, clampf(cmd_throttle, 0.0, 1.0), 2.0 * h)
	flaps = move_toward(flaps, flaps_notch / 3.0, h / 6.0)   # 0 -> 30 deg in 6 s
	var brake_cmd := 1.0 if parking_brake else clampf(cmd_brake, 0.0, 1.0)
	brake = move_toward(brake, brake_cmd, 4.0 * h)
	var gs := Vector2(velocity.x, velocity.z).length()
	var fade := lerpf(1.0, 0.3, clampf(gs / NOSE_STEER_FADE, 0.0, 1.0))
	nose_steer_deg = rudder * NOSE_STEER_MAX * fade


func _gust(agl: float) -> Vector3:
	if not turbulence_enabled:
		return Vector3.ZERO
	var t := _sim_time
	var amp := TURBULENCE_MS * clampf(agl / 150.0, 0.15, 1.0)
	# Sum of incommensurate sines: smooth, deterministic, no repeating pattern to notice.
	return amp * Vector3(
		0.6 * sin(t * 0.71) + 0.4 * sin(t * 1.93 + 1.3),
		0.5 * sin(t * 1.13 + 0.7) + 0.3 * sin(t * 2.71 + 2.1),
		0.6 * sin(t * 0.53 + 2.2) + 0.4 * sin(t * 1.61 + 0.4))


func _surface_cached(idx: int, wp: Vector3) -> int:
	var key := Vector2(wp.x, wp.z)
	if _surface_cache_pos[idx].distance_squared_to(key) > 0.25:
		_surface_cache_pos[idx] = key
		# Only query the surface when the point is anywhere near the ground (cheap path).
		if wp.y - ground_height(wp.x, wp.z) < 3.0:
			_surface_cache[idx] = surface_type(wp.x, wp.z)
	return _surface_cache[idx]


func _surface_props(surf: int) -> Array:
	if surf == int(_surface_ids.get("GRASS", 2)):
		return SURFACE_GRASS
	if surf == int(_surface_ids.get("SAND", 1)):
		return SURFACE_SAND
	if surf == int(_surface_ids.get("ROCK", 3)):
		return SURFACE_ROCK
	return SURFACE_RUNWAY


## Ground height with small deterministic bumps on unpaved surfaces.
func _bumpy_ground(wp: Vector3, amp: float) -> float:
	var gy := ground_height(wp.x, wp.z)
	if amp > 0.0:
		gy += amp * (0.5 + 0.25 * sin(wp.x * 1.37 + wp.z * 0.41) + 0.25 * sin(wp.z * 1.71 - wp.x * 0.29))
	return gy


func _crash(reason: String) -> void:
	crashed = true
	crash_reason = reason
	velocity = Vector3.ZERO
	angular_velocity = Vector3.ZERO
	_thrust = 0.0
	_engine_power = 0.0
	rpm = 0.0
	stall_warning = false


func _update_outputs() -> void:
	var bs := transform.basis
	var pos := transform.origin
	var rho := air_density(pos.y)
	var v_b := bs.transposed() * (velocity - wind_world)
	true_airspeed = v_b.length()
	airspeed_kt = true_airspeed * sqrt(rho / RHO0) * MS_TO_KT
	ground_speed_kt = Vector2(velocity.x, velocity.z).length() * MS_TO_KT
	altitude_ft = pos.y * M_TO_FT
	# Above the terrain or the sea surface, whichever is higher (wheel height).
	altitude_agl_ft = (pos.y - maxf(ground_height(pos.x, pos.z), 0.0) + GEAR_NOSE.y) * M_TO_FT
	vertical_speed_fpm = velocity.y * 60.0 * M_TO_FT
	var fwd := -bs.z
	heading_deg = fposmod(rad_to_deg(atan2(fwd.x, -fwd.z)), 360.0)
	pitch_deg = rad_to_deg(asin(clampf(fwd.y, -1.0, 1.0)))
	roll_deg = rad_to_deg(atan2(-bs.x.y, bs.y.y))
	if true_airspeed > 1.0:
		aoa_deg = rad_to_deg(atan2(-v_b.y, -v_b.z))
		sideslip_deg = rad_to_deg(asin(clampf(v_b.x / true_airspeed, -1.0, 1.0)))
	else:
		aoa_deg = 0.0
		sideslip_deg = 0.0
	accel_body_g = _accel_f2
	stall_warning = not crashed and airspeed_kt > 20.0 and aoa_deg > _stall_aoa - 4.0 \
		and not (on_ground and airspeed_kt < 40.0)
