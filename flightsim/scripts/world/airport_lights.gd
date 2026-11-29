class_name AirportLights
## Airfield lighting for runway 09/27: runway edge (white), threshold (green) / runway end
## (red), PAPI (4 boxes left of each touchdown aim point), REIL strobes, a short approach
## light stub, taxiway centreline (green) and edge (blue) lights and a rotating green/white
## beacon on the tower. All of it is one MultiMesh of glow sprites
## (shaders/airport_lights.gdshader, one draw call); `lights` (0 day .. 1 night, from the
## hour) makes them faint and small by day and big glows at dusk / night. On Forward+ two
## warm apron floodlights (OmniLight3D) light the concrete at night.

enum Kind { STEADY, PAPI, BEACON, STROBE, FLOOD }

const WHITE := Color(1.0, 0.92, 0.78)
const GREEN := Color(0.25, 1.0, 0.45)
const RED := Color(1.0, 0.12, 0.06)
const BLUE := Color(0.25, 0.45, 1.0)
const YELLOW := Color(1.0, 0.75, 0.25)

## PAPI unit transition angles (degrees), from the box nearest the runway outwards. On a 3°
## glide path the two inner boxes show red and the two outer ones white.
const PAPI_SETTINGS: Array[float] = [3.5, 3.1667, 2.8333, 2.5]
const PAPI_ALONG := 250.0       ## m from the threshold (the aiming-point marking)
const PAPI_OFFSET := 15.0       ## m from the runway edge to the inner box
const PAPI_SPACING := 9.0
const PAPI_HEIGHT := 1.0        ## light centre above the ground
const EDGE_SPACING := 55.0
## Apron floodlight poles: x offsets from the apron centre (between the hangars, and
## between the tower and the fuel station), head height above the apron.
const FLOOD_X: Array[float] = [-52.0, 52.0]
const FLOOD_HEIGHT := 12.0


## z of the floodlight poles, just inside the apron's north edge.
static func flood_z() -> float:
	return AirportLayout.APRON_CENTER.z - AirportLayout.APRON_SIZE.y * 0.5 + 1.5

const TAXI_SPACING := 15.0


## True when a PAPI box with transition angle `setting_deg` at `box` shows white to an eye
## at `eye` (above its setting), false for red (below). Mirrors the shader.
static func papi_is_white(eye: Vector3, box: Vector3, setting_deg: float) -> bool:
	var d := eye - box
	var ang := rad_to_deg(atan2(d.y, Vector2(d.x, d.z).length()))
	return ang > setting_deg


## World positions of the four PAPI boxes for the runway end `dir` (+1 = runway 09, landing
## east from the western threshold; -1 = runway 27), inner box first. They stand on the
## pilot's left: north of the centreline for 09, south for 27.
static func papi_boxes(dir: float) -> Array[Vector3]:
	var rc := AirportLayout.RUNWAY_CENTER
	var thr := rc.x - dir * AirportLayout.RUNWAY_LENGTH * 0.5
	var x := thr + dir * PAPI_ALONG
	var out: Array[Vector3] = []
	for k in 4:
		var across := AirportLayout.RUNWAY_WIDTH * 0.5 + PAPI_OFFSET + k * PAPI_SPACING
		out.append(Vector3(x, AirportLayout.RUNWAY_ELEVATION + PAPI_HEIGHT, rc.z - dir * across))
	return out


## Number of white boxes the pilot at `eye` sees on the PAPI of runway end `dir`
## (2 = on the glide path, 4 = too high, 0 = too low).
static func papi_white_count(eye: Vector3, dir: float) -> int:
	var n := 0
	var boxes := papi_boxes(dir)
	for k in 4:
		if papi_is_white(eye, boxes[k], PAPI_SETTINGS[k]):
			n += 1
	return n


var _records := PackedFloat32Array()


## `through_grass`: drawn over the low vegetation in front of it (see the shader).
func _add(pos: Vector3, col: Color, kind: int = Kind.STEADY, facing := NAN, param := 0.0, through_grass := false) -> void:
	var directional := 0.0 if is_nan(facing) else (2.0 if through_grass else 1.0)
	_records.append_array([1.0, 0.0, 0.0, pos.x, 0.0, 1.0, 0.0, pos.y, 0.0, 0.0, 1.0, pos.z,
		col.r, col.g, col.b, 1.0,
		float(kind), 0.0 if is_nan(facing) else facing, param, directional])


## Yaw (radians, 0 = +X) that faces aircraft approaching runway end `dir` (they come from
## -dir * X), and the opposite.
static func _towards_approach(dir: float) -> float:
	return PI if dir > 0.0 else 0.0


func build(parent: Node3D) -> MultiMeshInstance3D:
	var rc := AirportLayout.RUNWAY_CENTER
	var e := AirportLayout.RUNWAY_ELEVATION
	var half_l := AirportLayout.RUNWAY_LENGTH * 0.5
	var half_w := AirportLayout.RUNWAY_WIDTH * 0.5
	var lamp := e + 0.35
	# Runway edge lights, both sides, omnidirectional white.
	var n := int(floorf(AirportLayout.RUNWAY_LENGTH / EDGE_SPACING))
	for i in n + 1:
		var x := rc.x - half_l + AirportLayout.RUNWAY_LENGTH * i / n
		for side in [-1.0, 1.0]:
			_add(Vector3(x, lamp, rc.z + side * (half_w + 0.8)), WHITE)
	for dir: float in [1.0, -1.0]:
		var thr: float = rc.x - dir * half_l
		var out_yaw := _towards_approach(dir)
		var in_yaw := out_yaw + PI
		# Threshold (green, towards the approach) / runway end (red, towards the runway).
		for k in 9:
			var z := rc.z - half_w + 1.0 + k * (AirportLayout.RUNWAY_WIDTH - 2.0) / 8.0
			_add(Vector3(thr - dir * 0.6, lamp, z), GREEN, Kind.STEADY, out_yaw)
			_add(Vector3(thr - dir * 0.6, lamp, z), RED, Kind.STEADY, in_yaw)
		# REIL: a synchronised strobe pair beside the threshold.
		for side in [-1.0, 1.0]:
			_add(Vector3(thr - dir * 2.0, e + 1.2, rc.z + side * (half_w + 10.0)), WHITE, Kind.STROBE, out_yaw, 0.0, true)
		# PAPI.
		var boxes := papi_boxes(dir)
		for k in 4:
			_add(boxes[k], WHITE, Kind.PAPI, out_yaw, PAPI_SETTINGS[k], true)
		# Approach light stub: 5-light white bars every 60 m out to 300 m (on land only).
		for b in range(1, 6):
			var ax: float = thr - dir * 60.0 * b
			var gy := Island.height_at(ax, rc.z)
			if gy < 0.3:
				continue
			for k in 5:
				_add(Vector3(ax, gy + 1.0, rc.z + (k - 2) * 1.6), WHITE, Kind.STEADY, out_yaw, 0.0, true)
	_build_taxi_lights()
	# Rotating beacon on the tower roof (see airport.gd _build_props).
	var ac := AirportLayout.APRON_CENTER
	var apron_n := ac.z - AirportLayout.APRON_SIZE.y * 0.5
	_add(Vector3(ac.x + 34.0, e + 14.3, apron_n - 8.0), WHITE, Kind.BEACON, NAN, 0.0)
	# Floodlight heads (the light pools are in airport.gd _build_night_glow).
	for fx in FLOOD_X:
		_add(Vector3(ac.x + fx, e + FLOOD_HEIGHT, flood_z() + 0.6), Color(1.0, 0.85, 0.62), Kind.FLOOD)

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.0)
	mm.mesh = quad
	mm.instance_count = _records.size() / 20
	mm.buffer = _records
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/airport_lights.gdshader")
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "AirportLights"
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Sprites are built in the vertex shader: give the culler the whole airfield.
	mmi.custom_aabb = AABB(Vector3(rc.x - half_l - 400.0, e - 5.0, rc.z - 200.0),
		Vector3(AirportLayout.RUNWAY_LENGTH + 800.0, 40.0, 400.0))
	parent.add_child(mmi)
	return mmi


func _build_taxi_lights() -> void:
	var rects := Island.paved_rects()
	var rc := AirportLayout.RUNWAY_CENTER
	var ac := AirportLayout.APRON_CENTER
	var lamp := AirportLayout.RUNWAY_ELEVATION + 0.3
	var runway_north := rc.z - AirportLayout.RUNWAY_WIDTH * 0.5
	var lane_z := ac.z + 12.0
	var apron: Rect2 = rects[1]
	# Taxiway connectors: green centreline (lane to runway edge), blue edges.
	var openings: Array[Vector2] = []
	for k in [2, 3]:
		var r: Rect2 = rects[k]
		var cx := r.get_center().x
		openings.append(Vector2(r.position.x, r.end.x))
		var z := lane_z + 6.0
		while z < runway_north - 1.0:
			_add(Vector3(cx, lamp, z), GREEN)
			z += 7.5
		for ex in [r.position.x - 0.6, r.end.x + 0.6]:
			var zz := r.position.y + 2.0
			while zz < r.end.y - 1.0:
				_add(Vector3(ex, lamp, zz), BLUE)
				zz += 7.0
	# Apron taxi lane centreline (green).
	var x0: float = rects[2].get_center().x
	var x1: float = rects[3].get_center().x
	var x := x0
	while x <= x1 + 0.1:
		_add(Vector3(x, lamp, lane_z), GREEN)
		x += TAXI_SPACING
	# Apron edge (blue): south side except the taxiway openings, and the east / west sides.
	x = apron.position.x
	while x <= apron.end.x + 0.1:
		var open := false
		for o in openings:
			if x > o.x - 1.0 and x < o.y + 1.0:
				open = true
		if not open:
			_add(Vector3(x, lamp, apron.end.y + 0.6), BLUE)
		x += TAXI_SPACING
	for ex in [apron.position.x - 0.6, apron.end.x + 0.6]:
		var z := apron.position.y + 5.0
		while z < apron.end.y:
			_add(Vector3(ex, lamp, z), BLUE)
			z += TAXI_SPACING
	# Turn pads: blue along the outer (north) and inner edges.
	for k in [4, 5]:
		var r: Rect2 = rects[k]
		var px := r.position.x + 4.0
		while px < r.end.x:
			_add(Vector3(px, lamp, r.position.y - 0.6), BLUE)
			px += 10.0
		var inner_x := r.end.x + 0.6 if k == 4 else r.position.x - 0.6
		_add(Vector3(inner_x, lamp, r.position.y + 4.0), BLUE)
		_add(Vector3(inner_x, lamp, r.position.y + 10.0), BLUE)


## 0 by day .. 1 at night, from the hour (same sun model as environment_builder.gd).
static func night_factor(hour: float) -> float:
	var day_t := (hour - 5.8) / 12.4
	var sun_el := 80.0 * sin(PI * day_t)
	if day_t < -0.25 or day_t > 1.25:
		sun_el = -20.0  # sin() turns back up past the nadir
	return 1.0 - smoothstep(-3.0, 9.0, sun_el)
