extends Node3D
## Camera views around the aircraft.
##
## Flying views (cycled with Controls "camera_next", key C):
##   cockpit  pilot eye point, free look with mouse drag / hat / numpad, FOV 75, looking
##            7 deg down by default; the model's pilot figure is hidden in this view only
##   chase    smoothed, behind and above, follows the heading but not the bank
##   orbit    around the aircraft: mouse drag or look axes, wheel zooms
##   tower    fixed next to the airport tower, zooms to keep the aircraft visible
## Static showcase views for screenshots: overview, beach, airport.

const CYCLE: Array[String] = ["cockpit", "chase", "orbit", "tower"]
const STATIC_VIEWS: Array[String] = ["overview", "beach", "airport"]
const COCKPIT_FOV := 75.0
## Default cockpit look: pitched down so the instrument panel fills the lower part of the
## screen (glare shield at ~57 % height) while the runway still shows over the nose.
const COCKPIT_PITCH_DEG := -7.0
const CHASE_FOV := 65.0
const CHASE_DISTANCE := 13.0
const CHASE_HEIGHT := 3.2
const ORBIT_MIN := 6.0
const ORBIT_MAX := 120.0
const MOUSE_SENSITIVITY := 0.005      ## rad per pixel
const LOOK_RATE := 2.2                ## rad/s for look axes
## Just outside the south window of the control tower cab (airport.gd builds the tower at
## apron centre + (34, 0, -apron depth / 2 - 8), cab floor ~10 m up).
const TOWER_EYE := Vector3(
	AirportLayout.APRON_CENTER.x + 34.0,
	AirportLayout.RUNWAY_ELEVATION + 11.6,
	AirportLayout.APRON_CENTER.z - AirportLayout.APRON_SIZE.y * 0.5 - 8.0 + 3.6)

var view := "chase"
var camera: Camera3D

var _aircraft: Node3D
var _look_yaw := 0.0                  ## cockpit free look (persistent, mouse)
var _look_pitch := 0.0
var _hat_yaw := 0.0                   ## cockpit hat look (returns when released)
var _hat_pitch := 0.0
var _orbit_yaw := 0.0
var _orbit_pitch := 0.25
var _orbit_dist := 16.0
var _chase_offset := Vector3.ZERO
var _chase_valid := false
var _dragging := false
var _static_xf := {}
var _eye := Aircraft.EYE_POINT
var _pilot_shown := -1                ## last value pushed to the model's show_pilot (-1 = none)


func _ready() -> void:
	camera = Camera3D.new()
	camera.name = "Camera"
	camera.near = 0.05
	camera.far = 30000.0
	add_child(camera)
	camera.make_current()
	_build_static_views()
	# Use the visual model's eye point when the model module defines one.
	const IDS := "res://scripts/aircraft/model_ids.gd"
	if ResourceLoader.exists(IDS):
		var ids: Script = load(IDS)
		var consts: Dictionary = ids.get_script_constant_map() if ids else {}
		if consts.get("EYE_POINT") is Vector3:
			_eye = consts["EYE_POINT"]
	set_view(view)


func _get_aircraft() -> Node3D:
	if (_aircraft == null or not is_instance_valid(_aircraft)) and get_parent() != null:
		_aircraft = get_parent().get_node_or_null("Aircraft") as Node3D
	return _aircraft


## Switch to a named view (see the header). Unknown names are ignored with a warning.
func set_view(view_name: String) -> void:
	if not (view_name in CYCLE or view_name in STATIC_VIEWS):
		push_warning("CameraRig: unknown view '%s'" % view_name)
		return
	view = view_name
	_chase_valid = false
	_look_yaw = 0.0
	_look_pitch = 0.0
	var ac := _get_aircraft()
	if view == "orbit" and ac:
		var fwd := -ac.global_transform.basis.z
		_orbit_yaw = atan2(fwd.x, fwd.z)   # start behind the aircraft
	if camera:
		camera.fov = COCKPIT_FOV if view == "cockpit" else CHASE_FOV
		camera.near = 0.05 if view == "cockpit" else 0.25
		if view in STATIC_VIEWS:
			camera.global_transform = _static_xf[view]
			camera.fov = 55.0


func next_view() -> void:
	var i := CYCLE.find(view)
	set_view(CYCLE[(i + 1) % CYCLE.size()])


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
			_dragging = mb.pressed
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_MIDDLE:
			_look_yaw = 0.0
			_look_pitch = 0.0
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom(0.9)
		elif mb.pressed and mb.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom(1.0 / 0.9)
	elif event is InputEventMouseMotion and _dragging:
		var mm := event as InputEventMouseMotion
		if view == "cockpit":
			_look_yaw = clampf(_look_yaw - mm.relative.x * MOUSE_SENSITIVITY, -2.6, 2.6)
			_look_pitch = clampf(_look_pitch - mm.relative.y * MOUSE_SENSITIVITY, -1.2, 1.2)
		elif view == "orbit":
			_orbit_yaw -= mm.relative.x * MOUSE_SENSITIVITY
			_orbit_pitch = clampf(_orbit_pitch + mm.relative.y * MOUSE_SENSITIVITY, -1.3, 1.45)


func _zoom(f: float) -> void:
	if view == "orbit":
		_orbit_dist = clampf(_orbit_dist * f, ORBIT_MIN, ORBIT_MAX)
	elif view == "cockpit" and camera:
		camera.fov = clampf(camera.fov * f, 30.0, 95.0)


func _process(delta: float) -> void:
	var controls := get_node_or_null("/root/Controls")
	if controls and controls.pressed("camera_next"):
		next_view()
	var look := Vector2.ZERO
	if controls:
		look = Vector2(controls.axis("look_x"), controls.axis("look_y"))
	var ac := _get_aircraft()
	_sync_pilot(ac)
	if ac == null or camera == null or view in STATIC_VIEWS:
		return
	var axf := ac.global_transform
	match view:
		"cockpit":
			_update_cockpit(axf, look, delta)
		"chase":
			_update_chase(axf, delta)
		"orbit":
			_orbit_yaw -= look.x * LOOK_RATE * delta
			_orbit_pitch = clampf(_orbit_pitch + look.y * LOOK_RATE * delta, -1.3, 1.45)
			var dir := Vector3(sin(_orbit_yaw) * cos(_orbit_pitch), sin(_orbit_pitch), cos(_orbit_yaw) * cos(_orbit_pitch))
			_place(axf.origin + dir * _orbit_dist, axf.origin)
		"tower":
			var target := axf.origin
			_place(TOWER_EYE, target)
			var dist := TOWER_EYE.distance_to(target)
			camera.fov = clampf(rad_to_deg(2.0 * atan(14.0 / maxf(dist, 1.0))), 12.0, 60.0)  # >= 12 deg: tighter zoom fills the screen with far-LOD trees


## The visual model's pilot figure is shown in every view except the cockpit (it would sit
## around the camera there).
func _sync_pilot(ac: Node3D) -> void:
	if ac == null:
		return
	var want := 0 if view == "cockpit" else 1
	if want == _pilot_shown:
		return
	var model := ac.get_node_or_null("CessnaModel")
	if model and "show_pilot" in model:
		model.set("show_pilot", want == 1)
		_pilot_shown = want


func _update_cockpit(axf: Transform3D, look: Vector2, delta: float) -> void:
	# Hat / numpad look: swing towards up to 100 deg sideways / 45 deg up while held.
	var k := 1.0 - exp(-delta * 8.0)
	_hat_yaw = lerpf(_hat_yaw, -look.x * 1.75, k)
	_hat_pitch = lerpf(_hat_pitch, look.y * 0.8, k)
	var yaw := _look_yaw + _hat_yaw
	var pitch := clampf(deg_to_rad(COCKPIT_PITCH_DEG) + _look_pitch + _hat_pitch, -1.3, 1.3)
	var head := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, pitch)
	camera.global_transform = axf * Transform3D(head, _eye)


func _update_chase(axf: Transform3D, delta: float) -> void:
	var fwd := -axf.basis.z
	var flat := Vector3(fwd.x, 0.0, fwd.z)
	if flat.length_squared() < 1e-4:
		flat = Vector3(-axf.basis.y.x, 0.0, -axf.basis.y.z)   # pointing straight up/down
	flat = flat.normalized()
	# Follow the pitch a little so climbs / dives read clearly, but never the bank.
	var pitch_follow := clampf(fwd.y, -0.6, 0.6) * 0.5
	var want := -flat * CHASE_DISTANCE * cos(pitch_follow) + Vector3.UP * (CHASE_HEIGHT - CHASE_DISTANCE * sin(pitch_follow))
	if not _chase_valid:
		_chase_offset = want
		_chase_valid = true
	else:
		# Smooth the offset (not the absolute position) so the camera never lags behind.
		_chase_offset = _chase_offset.slerp(want, 1.0 - exp(-delta * 2.5))
		_chase_offset = _chase_offset.normalized() * want.length()
	_place(axf.origin + _chase_offset, axf.origin + Vector3.UP * 1.0 + flat * 4.0)


func _place(eye: Vector3, target: Vector3) -> void:
	var up := Vector3.UP
	if absf((target - eye).normalized().dot(up)) > 0.98:
		up = Vector3.FORWARD
	camera.global_transform = Transform3D(Basis.looking_at(target - eye, up), eye)


func _height(x: float, z: float) -> float:
	const PATH := "res://scripts/world/island.gd"
	if ResourceLoader.exists(PATH):
		var s: Script = load(PATH)
		if s and s.has_method("height_at"):
			return s.call("height_at", x, z)
	return 0.0


func _look(eye: Vector3, target: Vector3) -> Transform3D:
	return Transform3D(Basis.looking_at(target - eye, Vector3.UP), eye)


func _build_static_views() -> void:
	var rc := AirportLayout.RUNWAY_CENTER
	# Overview: high above the lagoon south-west of the island, looking over the airport
	# towards the volcano.
	_static_xf["overview"] = _look(Vector3(-1900.0, 950.0, 2900.0), Vector3(500.0, 40.0, -300.0))
	# Airport: elevated, from the south-west across the runway to the apron and hangars.
	_static_xf["airport"] = _look(Vector3(-230.0, rc.y + 32.0, rc.z + 150.0), Vector3(10.0, rc.y, rc.z - 55.0))
	# Beach: walk south from the runway until the sand meets the sea, stand on the beach
	# and look west along the shore.
	var x := 450.0
	var z := rc.z + 60.0
	while z < rc.z + 1200.0 and _height(x, z) > 0.6:
		z += 4.0
	var eye := Vector3(x, maxf(_height(x, z), 0.0) + 1.7, z - 6.0)
	_static_xf["beach"] = _look(eye, eye + Vector3(-60.0, -1.5, 18.0))
