extends Node3D
## Procedural visual model of a generic C172-style high-wing trainer, including the cockpit.
##
## Everything is generated in code at _ready() (< 1 s): one skinned MeshInstance3D with one
## surface per material (7 draw calls), driven by a Skeleton3D whose bones move the control
## surfaces, propeller, wheels, yokes and throttle. Animation reads the parent Aircraft's public
## state when present (see ARCHITECTURE.md); standalone the model shows neutral controls.
##
## Body axes: +X right, +Y up, -Z forward, origin = CG (wheel bottoms at y = -1.2).
## The pilot eye point is exposed as the child Marker3D "EyePoint" and as EYE_POINT.

const ID := preload("res://scripts/aircraft/model_ids.gd")
const MB := preload("res://scripts/aircraft/model_mesh_builder.gd")
const AF := preload("res://scripts/aircraft/model_airframe.gd")
const CP := preload("res://scripts/aircraft/model_cockpit.gd")
const LIV := preload("res://scripts/aircraft/model_livery.gd")

const EYE_POINT := ID.EYE_POINT

const ELEVATOR_MAX_DEG := 25.0
const AILERON_MAX_DEG := 20.0
const RUDDER_MAX_DEG := 24.0
const FLAP_MAX_DEG := 30.0
const FLAP_SLIDE := 0.12          # metres aft at full flap
const NOSE_STEER_DEG := 10.0
const YOKE_TRAVEL := 0.07         # metres aft at full nose-up
const YOKE_ROLL_DEG := 55.0
const THROTTLE_TRAVEL := 0.05
const GAUGE_INTERVAL := 0.05      # 20 Hz instrument update

# Control state (filled from the parent each frame, or set directly for previews).
var elevator := 0.0
var aileron := 0.0
var rudder := 0.0
var flaps := 0.0
var throttle := 0.0
var rpm := 0.0
var airspeed_kt := 0.0
var altitude_ft := 0.0
var vertical_speed_fpm := 0.0
var heading_deg := 0.0
var pitch_deg := 0.0
var roll_deg := 0.0
var on_ground := true
var ground_speed := 0.0
var lateral_g := 0.0
var lights_on := true
var nose_steer_deg := NAN                 # from the flight model when available
var wheel_compression := PackedFloat32Array([0.0, 0.0, 0.0])   # nose, left, right (m)

var skeleton: Skeleton3D
var mesh_instance: MeshInstance3D
var eye_marker: Marker3D
var triangle_count := 0
var build_ms := 0.0

var _rest: Array[Transform3D] = []      # global rest per bone
var _local_rest: Array[Transform3D] = []
var _mat_gauges: ShaderMaterial
var _mat_paint: ShaderMaterial
var _mat_interior: ShaderMaterial
var _sun: DirectionalLight3D
var _sun_searched := false
var _mat_disc: ShaderMaterial
var _mat_lights: ShaderMaterial
var _prop_angle := 0.0
var _disc_phase := 0.0
var _wheel_angle := 0.0
var _nose_wheel_angle := 0.0
var _gauge_timer := 0.0
var _prev_heading := 0.0
var _turn_rate := 0.0
var _parent_props: PackedStringArray = []
var _parent_checked := false


func _ready() -> void:
	var t0 := Time.get_ticks_usec()
	_build()
	build_ms = float(Time.get_ticks_usec() - t0) / 1000.0


func _build() -> void:
	for k in ID.BONE_COUNT:
		_rest.append(Transform3D.IDENTITY)
	var b := MB.new()
	var af := AF.new()
	af.build(b, _rest)
	var cp := CP.new()
	cp.build(b, _rest, af)
	triangle_count = b.triangle_count()

	var mats := _make_materials()
	var surface_map := {}
	var mesh := b.commit(mats, surface_map)

	skeleton = Skeleton3D.new()
	skeleton.name = "Skeleton"
	add_child(skeleton)
	var skin := Skin.new()
	for k in ID.BONE_COUNT:
		skeleton.add_bone(ID.BONE_NAMES[k])
	for k in ID.BONE_COUNT:
		var parent := ID.BONE_PARENTS[k]
		var local := _rest[k]
		if parent >= 0:
			skeleton.set_bone_parent(k, parent)
			local = _rest[parent].affine_inverse() * _rest[k]
		_local_rest.append(local)
		skeleton.set_bone_rest(k, local)
		skin.add_bind(k, _rest[k].affine_inverse())
	skeleton.reset_bone_poses()

	mesh_instance = MeshInstance3D.new()
	mesh_instance.name = "Mesh"
	mesh_instance.mesh = mesh
	mesh_instance.skin = skin
	skeleton.add_child(mesh_instance)
	mesh_instance.skeleton = NodePath("..")
	# Generous AABB so skinned parts never get culled.
	mesh_instance.custom_aabb = AABB(Vector3(-6.0, -1.5, -3.0), Vector3(12.0, 3.5, 9.5))

	eye_marker = Marker3D.new()
	eye_marker.name = "EyePoint"
	eye_marker.position = EYE_POINT
	add_child(eye_marker)
	_update_gauges()


func _make_materials() -> Array:
	var mats: Array = []
	mats.resize(MB.SURFACE_COUNT)
	var paint := ShaderMaterial.new()
	paint.shader = load("res://shaders/aircraft_paint.gdshader")
	paint.set_shader_parameter("reg_tex", LIV.registration_texture())
	mats[ID.S_PAINT] = paint
	_mat_paint = paint

	var glass := StandardMaterial3D.new()
	glass.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	glass.albedo_color = Color(0.22, 0.30, 0.34, 0.24)
	glass.roughness = 0.04
	glass.metallic_specular = 0.9
	glass.cull_mode = BaseMaterial3D.CULL_DISABLED
	mats[ID.S_GLASS] = glass

	_mat_interior = ShaderMaterial.new()
	_mat_interior.shader = load("res://shaders/aircraft_interior.gdshader")
	mats[ID.S_INTERIOR] = _mat_interior

	var metal := StandardMaterial3D.new()
	metal.vertex_color_use_as_albedo = true
	metal.metallic = 0.65
	metal.roughness = 0.32
	mats[ID.S_METAL] = metal

	_mat_gauges = ShaderMaterial.new()
	_mat_gauges.shader = load("res://shaders/aircraft_gauges.gdshader")
	mats[ID.S_GAUGES] = _mat_gauges

	_mat_lights = ShaderMaterial.new()
	_mat_lights.shader = load("res://shaders/aircraft_lights.gdshader")
	mats[ID.S_LIGHTS] = _mat_lights

	_mat_disc = ShaderMaterial.new()
	_mat_disc.shader = load("res://shaders/aircraft_prop_disc.gdshader")
	mats[ID.S_DISC] = _mat_disc
	return mats


# ---------------------------------------------------------------------------------------------
# Animation
# ---------------------------------------------------------------------------------------------

func _read_parent() -> void:
	var p := get_parent()
	if p == null:
		return
	if not _parent_checked:
		_parent_checked = true
		for prop in ["elevator", "aileron", "rudder", "flaps", "throttle", "rpm", "airspeed_kt",
				"altitude_ft", "vertical_speed_fpm", "heading_deg", "pitch_deg", "roll_deg", "on_ground",
				"velocity", "accel_body_g", "nose_steer_deg", "wheel_compression"]:
			if prop in p:
				_parent_props.append(prop)
	for prop in _parent_props:
		var v: Variant = p.get(prop)
		match prop:
			"velocity":
				if v is Vector3:
					ground_speed = Vector2((v as Vector3).x, (v as Vector3).z).length()
			"accel_body_g":
				if v is Vector3:
					lateral_g = (v as Vector3).x
			"on_ground":
				on_ground = bool(v)
			"wheel_compression":
				if v is PackedFloat32Array and (v as PackedFloat32Array).size() >= 3:
					wheel_compression = v
			_:
				if v is float or v is int:
					set(prop, float(v))


func _process(delta: float) -> void:
	if skeleton == null:
		return
	_read_parent()
	if not "velocity" in _parent_props:
		ground_speed = airspeed_kt * 0.5144
	# Control surfaces.
	var e := deg_to_rad(ELEVATOR_MAX_DEG) * clampf(elevator, -1.0, 1.0)
	var a := deg_to_rad(AILERON_MAX_DEG) * clampf(aileron, -1.0, 1.0)
	var r := deg_to_rad(RUDDER_MAX_DEG) * clampf(rudder, -1.0, 1.0)
	var f := clampf(flaps, 0.0, 1.0)
	_pose(ID.B_ELEVATOR, Transform3D(Basis(Vector3.RIGHT, -e), Vector3.ZERO))
	_pose(ID.B_AILERON_R, Transform3D(Basis(Vector3.RIGHT, -a), Vector3.ZERO))
	_pose(ID.B_AILERON_L, Transform3D(Basis(Vector3.RIGHT, a), Vector3.ZERO))
	var flap_xf := Transform3D(Basis(Vector3.RIGHT, deg_to_rad(FLAP_MAX_DEG) * f),
		Vector3(0.0, -0.025 * f, FLAP_SLIDE * f))
	_pose(ID.B_FLAP_L, flap_xf)
	_pose(ID.B_FLAP_R, flap_xf)
	_pose(ID.B_RUDDER, Transform3D(Basis(Vector3.UP, r), Vector3.ZERO))
	# Propeller: clockwise seen from the cockpit (= negative about +Z).
	_prop_angle = wrapf(_prop_angle - rpm / 60.0 * TAU * delta, 0.0, TAU)
	var disc_amount := smoothstep(700.0, 1300.0, rpm)
	var blades_visible := rpm < 1250.0
	var prop_xf := Transform3D(Basis(Vector3.BACK, _prop_angle), Vector3.ZERO)
	if not blades_visible:
		prop_xf = prop_xf.scaled_local(Vector3.ONE * 0.001)
	_pose(ID.B_PROP, prop_xf)
	_disc_phase = wrapf(_disc_phase - delta * (0.6 + rpm * 0.0004), 0.0, TAU)
	_mat_disc.set_shader_parameter("opacity", disc_amount)
	_mat_disc.set_shader_parameter("phase", _disc_phase)
	_pose(ID.B_DISC, Transform3D.IDENTITY.scaled_local(Vector3.ONE * (1.0 if disc_amount > 0.01 else 0.001)))
	# Wheels and nose steering.
	if on_ground:
		_wheel_angle = wrapf(_wheel_angle + ground_speed / 0.19 * delta, 0.0, TAU)
		_nose_wheel_angle = wrapf(_nose_wheel_angle + ground_speed / 0.16 * delta, 0.0, TAU)
	var steer := deg_to_rad(NOSE_STEER_DEG) * clampf(rudder, -1.0, 1.0) if on_ground else 0.0
	if not is_nan(nose_steer_deg):
		steer = deg_to_rad(nose_steer_deg)
	# Gear follows strut compression so the tyres stay on the ground.
	var wc := wheel_compression
	_pose(ID.B_NOSE_STEER, Transform3D(Basis(Vector3.UP, -steer), Vector3(0.0, clampf(wc[0], 0.0, 0.25), 0.0)))
	_pose(ID.B_GEAR_L, Transform3D(Basis.IDENTITY, Vector3(0.0, clampf(wc[1], 0.0, 0.25), 0.0)))
	_pose(ID.B_GEAR_R, Transform3D(Basis.IDENTITY, Vector3(0.0, clampf(wc[2], 0.0, 0.25), 0.0)))
	_pose(ID.B_NOSE_WHEEL, Transform3D(Basis(Vector3.RIGHT, _nose_wheel_angle), Vector3.ZERO))
	_pose(ID.B_WHEEL_L, Transform3D(Basis(Vector3.RIGHT, _wheel_angle), Vector3.ZERO))
	_pose(ID.B_WHEEL_R, Transform3D(Basis(Vector3.RIGHT, _wheel_angle), Vector3.ZERO))
	# Yokes: pull = aft, roll right = clockwise seen by the pilot.
	var yoke := Transform3D(Basis(Vector3.BACK, -deg_to_rad(YOKE_ROLL_DEG) * clampf(aileron, -1.0, 1.0)),
		Vector3(0.0, 0.0, YOKE_TRAVEL * clampf(elevator, -1.0, 1.0)))
	_pose(ID.B_YOKE_L, yoke)
	_pose(ID.B_YOKE_R, yoke)
	_pose(ID.B_THROTTLE, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, -THROTTLE_TRAVEL * clampf(throttle, 0.0, 1.0))))
	# Instruments at a reduced rate.
	if delta > 0.0:
		var dh := wrapf(heading_deg - _prev_heading, -180.0, 180.0)
		_turn_rate = lerpf(_turn_rate, dh / delta, clampf(delta * 3.0, 0.0, 1.0))
	_prev_heading = heading_deg
	_gauge_timer += delta
	if _gauge_timer >= GAUGE_INTERVAL:
		_gauge_timer = 0.0
		_update_gauges()


## Sets a bone pose as (rest * delta), delta given in the bone's own rest frame.
func _pose(bone: int, delta: Transform3D) -> void:
	var t := _local_rest[bone] * delta
	skeleton.set_bone_pose_position(bone, t.origin)
	skeleton.set_bone_pose_rotation(bone, t.basis.get_rotation_quaternion())
	skeleton.set_bone_pose_scale(bone, t.basis.get_scale())


func _update_gauges() -> void:
	var m := _mat_gauges
	m.set_shader_parameter("airspeed_kt", airspeed_kt)
	m.set_shader_parameter("pitch_deg", pitch_deg)
	m.set_shader_parameter("roll_deg", roll_deg)
	m.set_shader_parameter("altitude_ft", altitude_ft)
	m.set_shader_parameter("turn_rate", _turn_rate)
	m.set_shader_parameter("slip", clampf(-lateral_g * 6.0, -1.0, 1.0))
	m.set_shader_parameter("heading_deg", heading_deg)
	m.set_shader_parameter("vs_fpm", vertical_speed_fpm)
	m.set_shader_parameter("rpm", rpm)
	var tm := Time.get_time_dict_from_system()
	m.set_shader_parameter("clock_s", float(tm["hour"]) * 3600.0 + float(tm["minute"]) * 60.0 + float(tm["second"]))
	_update_cabin_light()
	var lon := 1.0 if lights_on else 0.0
	_mat_lights.set_shader_parameter("nav_on", lon)
	_mat_lights.set_shader_parameter("strobe_on", lon)
	_mat_lights.set_shader_parameter("beacon_on", lon)


## Cabin fill light follows the scene's sun (the cabin is lit by sky bounce through the
## windows); 1 in daylight, fading towards a dim night level.
func _update_cabin_light() -> void:
	if not _sun_searched and is_inside_tree():
		_sun_searched = true
		_sun = get_tree().root.find_child("Sun", true, false) as DirectionalLight3D
	var k := 1.0
	if _sun and is_instance_valid(_sun):
		k = clampf(_sun.light_energy / 1.1, 0.15, 1.0)
	_mat_paint.set_shader_parameter("cabin_light", k)
	_mat_interior.set_shader_parameter("cabin_light", k)


## Global (model-space) rest transform of a bone, e.g. for attaching effects.
func bone_rest(bone: int) -> Transform3D:
	return _rest[bone]
