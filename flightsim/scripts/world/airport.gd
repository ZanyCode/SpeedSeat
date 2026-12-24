extends Node3D
## Small island airstrip: runway 09/27 with painted markings, taxiway connectors, concrete
## apron, two hangars, terminal hut, control tower, fuel station, windsock (animated,
## streaming west with the easterly trade wind), a few parked high-wing aircraft and the
## airfield lighting (AirportLights: runway / threshold / PAPI / taxiway lights, beacon).
## Draw calls: paved surface 1, all buildings/props 1, windsock 1, lights 1.

const MASK_PX := 0.25  ## metres per mask texel

const WHITE := Color(1, 0, 0)
const YELLOW := Color(0, 1, 0)

var _elev := AirportLayout.RUNWAY_ELEVATION
var _mask: Image
var _mask_rect := Rect2()
var _lights_mat: ShaderMaterial
var _glow_mat: ShaderMaterial
var _floods: Array[OmniLight3D] = []
var _night := -1.0
var _hour_check := 0.0


func _ready() -> void:
	var t0 := Time.get_ticks_msec()
	_build_paved()
	_build_props()
	_build_windsock()
	_build_lights()
	print("Airport: %d ms" % (Time.get_ticks_msec() - t0))


# ------------------------------------------------------------- paved areas ---

func _build_paved() -> void:
	var rects := Island.paved_rects()
	var bounds := rects[0]
	for r in rects:
		bounds = bounds.merge(r)
	_mask_rect = bounds.grow(4.0)
	var w := int(ceil(_mask_rect.size.x / MASK_PX))
	var h := int(ceil(_mask_rect.size.y / MASK_PX))
	_mask = Image.create(w, h, false, Image.FORMAT_RGB8)
	_mask.fill(Color(0, 0, 0))
	# Concrete apron (blue channel).
	_paint_rect(rects[1], Color(0, 0, 1))
	# Taxiway shoulders: weathered, lighter asphalt (half-way towards concrete).
	for r in _shoulders(rects):
		_paint_shoulder(r)
	_paint_runway_markings()
	_paint_taxi_markings(rects)
	_mask.generate_mipmaps()
	var mask_tex := ImageTexture.create_from_image(_mask)

	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/paved.gdshader")
	mat.set_shader_parameter("mask_tex", mask_tex)
	mat.set_shader_parameter("detail_tex", WorldNoiseTextures.detail_texture())
	for t in ["asphalt", "concrete"]:
		mat.set_shader_parameter(t + "_tex", load("res://assets/airport/%s_albedo.jpg" % t))
		mat.set_shader_parameter(t + "_nrm", load("res://assets/airport/%s_normal.jpg" % t))
	mat.set_shader_parameter("mask_rect", Vector4(_mask_rect.position.x, _mask_rect.position.y, w * MASK_PX, h * MASK_PX))
	mat.set_shader_parameter("runway_center", AirportLayout.RUNWAY_CENTER)
	mat.set_shader_parameter("runway_half_length", AirportLayout.RUNWAY_LENGTH * 0.5)

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for r in rects:
		_add_tiled_rect(st, r, 50.0)
	for r in _shoulders(rects):
		_add_tiled_rect(st, r, 50.0)
	st.index()
	var mesh := st.commit()
	mesh.surface_set_material(0, mat)
	var mi := MeshInstance3D.new()
	mi.name = "Paved"
	mi.mesh = mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


## 3 m shoulders on both sides of the taxiway connectors (the terrain is already sunk
## within 3 m of every paved rectangle, see Island._chunk_instance).
func _shoulders(rects: Array[Rect2]) -> Array[Rect2]:
	var out: Array[Rect2] = []
	for k in [2, 3]:
		var r := rects[k]
		out.append(Rect2(r.position.x - 3.0, r.position.y, 3.0, r.size.y))
		out.append(Rect2(r.end.x, r.position.y, 3.0, r.size.y))
	return out


func _paint_shoulder(r: Rect2) -> void:
	var x0 := clampi(int(round((r.position.x - _mask_rect.position.x) / MASK_PX)), 0, _mask.get_width())
	var z0 := clampi(int(round((r.position.y - _mask_rect.position.y) / MASK_PX)), 0, _mask.get_height())
	var x1 := clampi(int(round((r.end.x - _mask_rect.position.x) / MASK_PX)), 0, _mask.get_width())
	var z1 := clampi(int(round((r.end.y - _mask_rect.position.y) / MASK_PX)), 0, _mask.get_height())
	if x1 > x0 and z1 > z0:
		_mask.fill_rect(Rect2i(x0, z0, x1 - x0, z1 - z0), Color(0.0, 0.0, 0.42))


func _add_tiled_rect(st: SurfaceTool, r: Rect2, tile: float) -> void:
	var nx := maxi(1, ceili(r.size.x / tile))
	var nz := maxi(1, ceili(r.size.y / tile))
	st.set_normal(Vector3.UP)
	for i in nx:
		for j in nz:
			var x0 := r.position.x + r.size.x * i / nx
			var x1 := r.position.x + r.size.x * (i + 1) / nx
			var z0 := r.position.y + r.size.y * j / nz
			var z1 := r.position.y + r.size.y * (j + 1) / nz
			var a := Vector3(x0, _elev, z0)
			var b := Vector3(x1, _elev, z0)
			var c := Vector3(x1, _elev, z1)
			var d := Vector3(x0, _elev, z1)
			for v in [a, b, c, a, c, d]:
				st.add_vertex(v)


## Paints an axis-aligned world rectangle (x/z) into the mask, adding to existing paint.
func _paint_rect(r: Rect2, col: Color) -> void:
	var x0 := int(round((r.position.x - _mask_rect.position.x) / MASK_PX))
	var z0 := int(round((r.position.y - _mask_rect.position.y) / MASK_PX))
	var x1 := int(round((r.end.x - _mask_rect.position.x) / MASK_PX))
	var z1 := int(round((r.end.y - _mask_rect.position.y) / MASK_PX))
	x0 = clampi(x0, 0, _mask.get_width())
	x1 = clampi(x1, 0, _mask.get_width())
	z0 = clampi(z0, 0, _mask.get_height())
	z1 = clampi(z1, 0, _mask.get_height())
	if x1 <= x0 or z1 <= z0:
		return
	if col.b > 0.5:
		_mask.fill_rect(Rect2i(x0, z0, x1 - x0, z1 - z0), col)
		return
	# Paint keeps the concrete flag (blue) of what is underneath: paint per row segment.
	for z in range(z0, z1):
		var under := _mask.get_pixel(x0, z).b
		_mask.fill_rect(Rect2i(x0, z, x1 - x0, 1), Color(col.r, col.g, under))


## Rectangle in runway-relative coordinates: `along` metres from the threshold (towards
## the far end) and `across` metres right of the centreline, for the end `dir` (+1 = the
## western threshold of runway 09, -1 = the eastern threshold of 27).
func _rw_rect(dir: float, along0: float, along1: float, across0: float, across1: float, col: Color) -> void:
	var rc := AirportLayout.RUNWAY_CENTER
	var thr := rc.x - dir * AirportLayout.RUNWAY_LENGTH * 0.5
	var xa := thr + dir * along0
	var xb := thr + dir * along1
	# Right of the centreline is +z (south) when landing east, -z when landing west.
	var za := rc.z + dir * across0
	var zb := rc.z + dir * across1
	_paint_rect(Rect2(minf(xa, xb), minf(za, zb), absf(xb - xa), absf(zb - za)), col)


func _paint_runway_markings() -> void:
	var half_w := AirportLayout.RUNWAY_WIDTH * 0.5
	var length := AirportLayout.RUNWAY_LENGTH
	# Side stripes along the full length.
	_rw_rect(1.0, 0.0, length, half_w - 1.4, half_w - 0.5, WHITE)
	_rw_rect(1.0, 0.0, length, -half_w + 0.5, -half_w + 1.4, WHITE)
	for dir in [1.0, -1.0]:
		# Threshold line + "piano keys".
		_rw_rect(dir, 1.0, 2.2, -half_w + 0.5, half_w - 0.5, WHITE)
		for k in 4:
			var off := 1.7 + k * 2.75
			_rw_rect(dir, 6.0, 36.0, off - 0.9, off + 0.9, WHITE)
			_rw_rect(dir, 6.0, 36.0, -off - 0.9, -off + 0.9, WHITE)
		# Designation numbers, read from the approach.
		var text := "09" if dir > 0.0 else "27"
		_paint_number(dir, text, 44.0)
		# Touchdown zone bars (3 / 2) and aiming point.
		for k in 3:
			var off := 3.6 + k * 2.4
			_rw_rect(dir, 150.0, 172.5, off, off + 1.6, WHITE)
			_rw_rect(dir, 150.0, 172.5, -off - 1.6, -off, WHITE)
		_rw_rect(dir, 225.0, 270.0, 3.2, 7.2, WHITE)
		_rw_rect(dir, 225.0, 270.0, -7.2, -3.2, WHITE)
		for k in 2:
			var off := 3.6 + k * 2.4
			_rw_rect(dir, 330.0, 352.5, off, off + 1.6, WHITE)
			_rw_rect(dir, 330.0, 352.5, -off - 1.6, -off, WHITE)
	# Centreline dashes between the numbers.
	var s := 66.0
	while s + 30.0 < length - 66.0:
		_rw_rect(1.0, s, s + 30.0, -0.45, 0.45, WHITE)
		s += 50.0


## Simple seven-segment style digits, 9 m tall and 4 m wide, stroke 1 m.
const SEGMENTS := {
	"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
	"5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
}


func _paint_number(dir: float, text: String, along0: float) -> void:
	var digit_w := 4.0
	var gap := 1.6
	var total := digit_w * text.length() + gap * (text.length() - 1)
	for i in text.length():
		var left := -total * 0.5 + i * (digit_w + gap)  # across, from the pilot's left
		_paint_digit(dir, text[i], along0, left)


func _paint_digit(dir: float, ch: String, a0: float, c0: float) -> void:
	var t := 1.0     # stroke
	var w := 4.0
	var hgt := 9.0
	var segs: String = SEGMENTS.get(ch, "")
	# Segment rectangles in (along from a0 = bottom of the digit, across from c0 = left).
	for sgm in segs:
		match sgm:
			"a":
				_rw_rect(dir, a0 + hgt - t, a0 + hgt, c0, c0 + w, WHITE)
			"d":
				_rw_rect(dir, a0, a0 + t, c0, c0 + w, WHITE)
			"g":
				_rw_rect(dir, a0 + hgt * 0.5 - t * 0.5, a0 + hgt * 0.5 + t * 0.5, c0, c0 + w, WHITE)
			"b":
				_rw_rect(dir, a0 + hgt * 0.5, a0 + hgt, c0 + w - t, c0 + w, WHITE)
			"c":
				_rw_rect(dir, a0, a0 + hgt * 0.5, c0 + w - t, c0 + w, WHITE)
			"e":
				_rw_rect(dir, a0, a0 + hgt * 0.5, c0, c0 + t, WHITE)
			"f":
				_rw_rect(dir, a0 + hgt * 0.5, a0 + hgt, c0, c0 + t, WHITE)


func _paint_taxi_markings(rects: Array[Rect2]) -> void:
	var rc := AirportLayout.RUNWAY_CENTER
	var ac := AirportLayout.APRON_CENTER
	var runway_north := rc.z - AirportLayout.RUNWAY_WIDTH * 0.5
	var lane_z := ac.z + 12.0
	for k in [2, 3]:
		var r := rects[k]
		var cx := r.get_center().x
		# Centreline from the apron lane to the runway centreline.
		_paint_rect(Rect2(cx - 0.15, lane_z, 0.3, rc.z - lane_z), YELLOW)
		# Edge markings: a double yellow line along both taxiway edges.
		for ex in [r.position.x + 0.3, r.position.x + 0.85, r.end.x - 0.55, r.end.x - 1.1]:
			_paint_rect(Rect2(ex, r.position.y, 0.25, runway_north - r.position.y - 0.5), YELLOW)
		# Hold-short marking: two solid and two dashed lines across the taxiway.
		var hz := runway_north - 9.0
		_paint_rect(Rect2(r.position.x, hz - 1.0, r.size.x, 0.3), YELLOW)
		_paint_rect(Rect2(r.position.x, hz - 0.4, r.size.x, 0.3), YELLOW)
		var x := r.position.x
		while x < r.end.x:
			_paint_rect(Rect2(x, hz + 0.3, 0.9, 0.3), YELLOW)
			_paint_rect(Rect2(x, hz + 0.9, 0.9, 0.3), YELLOW)
			x += 1.8
	# Apron taxi lane and parking stands.
	var ax0 := rects[2].get_center().x
	var ax1 := rects[3].get_center().x
	_paint_rect(Rect2(ax0, lane_z - 0.15, ax1 - ax0, 0.3), YELLOW)
	for sx in _stand_positions():
		_paint_rect(Rect2(sx - 0.15, ac.z - 24.0, 0.3, lane_z - (ac.z - 24.0)), YELLOW)
		_paint_rect(Rect2(sx - 2.0, ac.z - 24.0, 4.0, 0.4), YELLOW)
	# Apron edge line.
	var ap := rects[1]
	_paint_rect(Rect2(ap.position.x + 1.0, ap.position.y + 1.0, ap.size.x - 2.0, 0.25), YELLOW)


func _stand_positions() -> Array[float]:
	var ac := AirportLayout.APRON_CENTER
	return [ac.x - 62.0, ac.x - 32.0, ac.x + 30.0, ac.x + 58.0]


# ------------------------------------------------------------------- props ---

func _build_props() -> void:
	var b := WorldMeshBuilder.new()
	var ac := AirportLayout.APRON_CENTER
	var apron_n := ac.z - AirportLayout.APRON_SIZE.y * 0.5
	var e := _elev

	# Big hangar (doors open to the apron), small hangar.
	_hangar(b, Vector3(ac.x - 72.0, e, apron_n - 12.5), Vector2(32.0, 24.0), 7.5,
		Color(0.78, 0.80, 0.80, 0.6), Color(0.70, 0.24, 0.17, 0.7))
	_hangar(b, Vector3(ac.x - 38.0, e, apron_n - 9.5), Vector2(20.0, 18.0), 5.5,
		Color(0.86, 0.84, 0.76, 0.7), Color(0.18, 0.50, 0.55, 0.6))
	# Terminal: pastel yellow hut with a veranda.
	var tpos := Vector3(ac.x + 10.0, e, apron_n - 7.0)
	var txf := Transform3D(Basis(), tpos)
	b.box(txf.translated(Vector3(0, -1.5, 0)), Vector3(18.0, 5.0, 9.0), Color(0.97, 0.83, 0.47, 0.9))
	b.gable_roof(txf.translated(Vector3(0, 3.5, 0)), 18.0, 9.0, 2.4, 0.7, Color(0.80, 0.33, 0.20, 0.7), Color(0.97, 0.95, 0.90, 0.9))
	for i in 5:
		var wx := -7.0 + i * 3.5
		b.box(txf.translated(Vector3(wx, 1.0, 4.52)), Vector3(1.6, 1.4, 0.05), Color(0.20, 0.32, 0.40, 0.1))
	b.box(txf.translated(Vector3(0, 3.1, 7.0)), Vector3(18.0, 0.25, 5.0), Color(0.95, 0.95, 0.92, 0.8))  # veranda roof
	for i in 4:
		b.box(txf.translated(Vector3(-8.0 + i * 5.33, 0.0, 9.2)), Vector3(0.25, 3.1, 0.25), Color(0.95, 0.95, 0.92, 0.8))
	# Control tower.
	var tw := Transform3D(Basis(), Vector3(ac.x + 34.0, e, apron_n - 8.0))
	b.box(tw.translated(Vector3(0, -1.5, 0)), Vector3(4.5, 11.5, 4.5), Color(0.95, 0.94, 0.90, 0.9))
	b.box(tw.translated(Vector3(0, 10.0, 0)), Vector3(6.4, 0.4, 6.4), Color(0.85, 0.85, 0.82, 0.9))
	b.box(tw.translated(Vector3(0, 10.4, 0)), Vector3(5.6, 2.6, 5.6), Color(0.16, 0.30, 0.36, 0.08))
	b.box(tw.translated(Vector3(0, 13.0, 0)), Vector3(6.8, 0.45, 6.8), Color(0.80, 0.33, 0.20, 0.7))
	b.cylinder(tw.translated(Vector3(1.8, 13.4, 1.8)), 0.06, 0.03, 0.0, 4.0, 4, Color(0.8, 0.8, 0.8, 0.5))
	# Fuel station: horizontal tank on supports and a red pump.
	var fx := Transform3D(Basis(), Vector3(ac.x + 88.0, e, apron_n - 6.0))
	b.box(fx.translated(Vector3(-2.0, 0, 0)), Vector3(0.4, 1.2, 1.6), Color(0.5, 0.5, 0.5, 0.9))
	b.box(fx.translated(Vector3(2.0, 0, 0)), Vector3(0.4, 1.2, 1.6), Color(0.5, 0.5, 0.5, 0.9))
	b.cylinder(fx.translated(Vector3(-3.0, 2.25, 0)) * Transform3D(Basis(Vector3.BACK, -PI * 0.5), Vector3.ZERO),
		1.15, 1.15, 0.0, 6.0, 10, Color(0.96, 0.96, 0.94, 0.5))
	b.box(Transform3D(Basis(), Vector3(ac.x + 92.0, e, apron_n + 3.0)), Vector3(0.9, 1.7, 0.6), Color(0.85, 0.12, 0.10, 0.4))
	# Apron floodlight poles with a lamp head (the light is in airport_lights.gd).
	for flx in AirportLights.FLOOD_X:
		var pole := Vector3(ac.x + flx, e, AirportLights.flood_z())
		b.cylinder(Transform3D(Basis(), pole), 0.18, 0.12, 0.0, AirportLights.FLOOD_HEIGHT, 6, Color(0.62, 0.63, 0.64, 0.5))
		b.box(Transform3D(Basis(), pole + Vector3(0, AirportLights.FLOOD_HEIGHT - 0.3, 0.35)), Vector3(1.6, 0.4, 0.7), Color(0.30, 0.30, 0.32, 0.6))
	# Windsock pole (the sock itself is animated separately).
	var ws := _windsock_base()
	b.cylinder(Transform3D(Basis(), ws), 0.09, 0.07, 0.0, 6.0, 6, Color(0.85, 0.85, 0.85, 0.6))
	b.box(Transform3D(Basis(), ws), Vector3(2.0, 0.3, 2.0), Color(0.9, 0.9, 0.88, 0.9))
	# Parked aircraft, nose towards the taxi lane (south).
	var liveries := [Color(0.80, 0.12, 0.12), Color(0.10, 0.30, 0.70), Color(0.95, 0.60, 0.10), Color(0.10, 0.50, 0.40)]
	var stands := _stand_positions()
	for i in stands.size():
		if i == 2:
			continue  # leave one stand free
		_parked_plane(b, Vector3(stands[i], e, ac.z - 18.0), liveries[i])
	var mi := MeshInstance3D.new()
	mi.name = "Buildings"
	mi.mesh = b.to_mesh(WorldMeshBuilder.props_material())
	add_child(mi)


func _hangar(b: WorldMeshBuilder, base: Vector3, size: Vector2, wall_h: float, wall: Color, roof: Color) -> void:
	var xf := Transform3D(Basis(), base)
	b.box(xf.translated(Vector3(0, -1.5, 0)), Vector3(size.x, wall_h + 1.5, size.y), wall)
	b.gable_roof(xf.translated(Vector3(0, wall_h, 0)), size.x, size.y, size.y * 0.22, 0.6, roof, wall)
	# Open door: dark interior panel on the south (apron) face, white door frame.
	var door_w := size.x * 0.78
	var door_h := wall_h * 0.82
	b.box(xf.translated(Vector3(0, 0, size.y * 0.5 + 0.02)), Vector3(door_w, door_h, 0.06), Color(0.10, 0.10, 0.11, 1.0))
	b.box(xf.translated(Vector3(0, door_h, size.y * 0.5 + 0.03)), Vector3(door_w + 0.6, 0.35, 0.08), Color(0.95, 0.95, 0.95, 0.8))
	# Door panels pushed aside.
	b.box(xf.translated(Vector3(-door_w * 0.5 - 0.6, 0, size.y * 0.5 + 0.25)), Vector3(door_w * 0.12, door_h, 0.2), wall.darkened(0.12))
	b.box(xf.translated(Vector3(door_w * 0.5 + 0.6, 0, size.y * 0.5 + 0.25)), Vector3(door_w * 0.12, door_h, 0.2), wall.darkened(0.12))


## Simple high-wing single (about Cessna size) facing +z.
func _parked_plane(b: WorldMeshBuilder, pos: Vector3, stripe: Color) -> void:
	var white := Color(0.95, 0.95, 0.95, 0.35)
	stripe.a = 0.35
	var xf := Transform3D(Basis(Vector3.UP, sin(pos.x * 0.37) * 0.12), pos)
	b.box(xf.translated_local(Vector3(0, 0.9, 0.3)), Vector3(1.1, 1.3, 3.6), white)         # cabin
	b.box(xf.translated_local(Vector3(0, 1.15, -2.8)), Vector3(0.6, 0.7, 3.0), white)       # tail cone
	b.box(xf.translated_local(Vector3(0, 1.05, 0.3)), Vector3(1.12, 0.18, 3.62), stripe)    # cheat line
	b.box(xf.translated_local(Vector3(0, 0.95, 2.4)), Vector3(0.9, 0.9, 0.8), white)       # cowling
	b.box(xf.translated_local(Vector3(0, 2.2, 0.6)), Vector3(10.8, 0.14, 1.5), white)       # wing
	b.box(xf.translated_local(Vector3(4.8, 2.21, 0.6)), Vector3(1.2, 0.15, 1.52), stripe)   # wing tips
	b.box(xf.translated_local(Vector3(-4.8, 2.21, 0.6)), Vector3(1.2, 0.15, 1.52), stripe)
	b.box(xf.translated_local(Vector3(0, 1.3, -4.1)), Vector3(3.4, 0.1, 0.9), white)       # stabiliser
	b.box(xf.translated_local(Vector3(0, 1.4, -4.1)), Vector3(0.1, 1.5, 1.0), stripe)      # fin
	b.box(xf.translated_local(Vector3(0, 0.8, 2.85)), Vector3(1.8, 0.12, 0.06), Color(0.15, 0.15, 0.15, 0.5))  # prop
	for sx in [-1.2, 1.2]:
		b.box(xf.translated_local(Vector3(sx, 0.0, 0.0)), Vector3(0.18, 0.55, 0.45), Color(0.12, 0.12, 0.12, 0.8))
	b.box(xf.translated_local(Vector3(0, 0.0, 2.2)), Vector3(0.16, 0.5, 0.4), Color(0.12, 0.12, 0.12, 0.8))
	# Struts.
	b.box(xf.translated_local(Vector3(1.4, 1.2, 0.6)) * Transform3D(Basis(Vector3.BACK, 0.9), Vector3.ZERO), Vector3(0.08, 1.7, 0.2), white)
	b.box(xf.translated_local(Vector3(-1.4, 1.2, 0.6)) * Transform3D(Basis(Vector3.BACK, -0.9), Vector3.ZERO), Vector3(0.08, 1.7, 0.2), white)


func _windsock_base() -> Vector3:
	var rc := AirportLayout.RUNWAY_CENTER
	return Vector3(rc.x - AirportLayout.RUNWAY_LENGTH * 0.5 + 160.0, _elev, rc.z - AirportLayout.RUNWAY_WIDTH * 0.5 - 30.0)


func _build_windsock() -> void:
	var b := WorldMeshBuilder.new()
	var length := 3.6
	var rings := 10
	var sides := 10
	for i in rings:
		var s0 := float(i) / rings
		var s1 := float(i + 1) / rings
		var r0 := lerpf(0.42, 0.18, s0)
		var r1 := lerpf(0.42, 0.18, s1)
		var col := Color(0.98, 0.38, 0.08) if int(s0 * 5.0) % 2 == 0 else Color(0.97, 0.97, 0.95)
		for k in sides:
			var a0 := TAU * k / sides
			var a1 := TAU * (k + 1) / sides
			var p00 := Vector3(-s0 * length, sin(a0) * r0, cos(a0) * r0)
			var p01 := Vector3(-s0 * length, sin(a1) * r0, cos(a1) * r0)
			var p10 := Vector3(-s1 * length, sin(a0) * r1, cos(a0) * r1)
			var p11 := Vector3(-s1 * length, sin(a1) * r1, cos(a1) * r1)
			b.quad(p00, p01, p11, p10, col)
	var mat := ShaderMaterial.new()
	mat.shader = load("res://shaders/windsock.gdshader")
	mat.set_shader_parameter("sock_length", length)
	var mi := MeshInstance3D.new()
	mi.name = "Windsock"
	mi.mesh = b.to_mesh(mat)
	# Trade wind from the east: the sock streams towards the west (-X), which is the
	# mesh's local -X already.
	mi.position = _windsock_base() + Vector3(0.0, 5.7, 0.0)
	add_child(mi)


# ------------------------------------------------------------------ lights ---

func _build_lights() -> void:
	var mmi := AirportLights.new().build(self)
	_lights_mat = mmi.material_override as ShaderMaterial
	var fp := RenderingServer.get_current_rendering_method() == "forward_plus"
	_build_night_glow(fp)
	# Forward+ only: two warm floodlights on the apron (per-light OmniLights would be too
	# many; the compatibility renderer keeps the sprites only).
	if fp:
		var ac := AirportLayout.APRON_CENTER
		for fx in AirportLights.FLOOD_X:
			var l := OmniLight3D.new()
			l.name = "ApronFlood"
			l.position = Vector3(ac.x + fx, _elev + AirportLights.FLOOD_HEIGHT - 1.0, AirportLights.flood_z() + 8.0)
			l.light_color = Color(1.0, 0.82, 0.6)
			l.omni_range = 75.0
			l.omni_attenuation = 1.2
			l.shadow_enabled = false
			l.visible = false
			add_child(l)
			_floods.append(l)
	_update_lights(true)


## Night glow (shaders/airport_glow.gdshader, one draw call): lit tower cab, hangar door
## openings, terminal windows and the floodlight pools on the apron.
func _build_night_glow(fp: bool) -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var ac := AirportLayout.APRON_CENTER
	var apron_n := ac.z - AirportLayout.APRON_SIZE.y * 0.5
	var e := _elev
	var warm := Color(1.0, 0.78, 0.48, 0.0)
	# Tower cab: four glass sides (see _build_props for the tower geometry).
	var tc := Vector3(ac.x + 34.0, e + 10.7, apron_n - 8.0)
	var cab := Color(0.95, 0.85, 0.62, 0.0) * 0.75
	cab.a = 0.0
	for k in 4:
		var n := Vector3(cos(k * PI * 0.5), 0.0, sin(k * PI * 0.5))
		var t := Vector3(-n.z, 0.0, n.x)
		_glow_quad(st, tc + n * 2.83, t * 2.6, Vector3(0, 2.0, 0), cab)
	# Hangar door openings (south faces, see _hangar) and terminal windows.
	for h in [[Vector3(ac.x - 72.0, e, apron_n - 12.5), Vector2(32.0, 24.0), 7.5],
			[Vector3(ac.x - 38.0, e, apron_n - 9.5), Vector2(20.0, 18.0), 5.5]]:
		var base: Vector3 = h[0]
		var size: Vector2 = h[1]
		var door_w: float = size.x * 0.78
		var door_h: float = float(h[2]) * 0.82
		var c := warm * 0.55
		c.a = 0.0
		_glow_quad(st, base + Vector3(-door_w * 0.5, 0.0, size.y * 0.5 + 0.1), Vector3(door_w, 0, 0), Vector3(0, door_h, 0), c)
	var tpos := Vector3(ac.x + 10.0, e, apron_n - 7.0)
	for i in 5:
		var wc := warm * 0.8
		wc.a = 0.0
		_glow_quad(st, tpos + Vector3(-7.8 + i * 3.5, 1.0, 4.6), Vector3(1.6, 0, 0), Vector3(0, 1.4, 0), wc)
	# Floodlight pools on the apron, south of the poles.
	var r := 30.0
	for fx in AirportLights.FLOOD_X:
		var c := Vector3(ac.x + fx, e + 0.1, AirportLights.flood_z() + 16.0)
		var pc := Color(1.0, 0.78, 0.5, 1.0)
		_glow_quad(st, c + Vector3(-r, 0, -r), Vector3(2.0 * r, 0, 0), Vector3(0, 0, 2.0 * r), pc)
	var mi := MeshInstance3D.new()
	mi.name = "NightGlow"
	mi.mesh = st.commit()
	_glow_mat = ShaderMaterial.new()
	_glow_mat.shader = load("res://shaders/airport_glow.gdshader")
	_glow_mat.set_shader_parameter("pool_gain", 0.35 if fp else 1.0)
	mi.material_override = _glow_mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


## Quad from corner `o` spanned by `u` and `v` (UV 0..1 over it), vertex colour `c`.
func _glow_quad(st: SurfaceTool, o: Vector3, u: Vector3, v: Vector3, c: Color) -> void:
	var p := [o, o + u, o + u + v, o + v]
	var uv := [Vector2(0, 0), Vector2(1, 0), Vector2(1, 1), Vector2(0, 1)]
	for i in [0, 1, 2, 0, 2, 3]:
		st.set_color(c)
		st.set_uv(uv[i])
		st.add_vertex(p[i])


func _process(delta: float) -> void:
	_hour_check -= delta
	if _hour_check <= 0.0:
		_hour_check = 0.5
		_update_lights(false)


func _update_lights(force: bool) -> void:
	var env := get_parent().get_node_or_null("Environment") if get_parent() else null
	var hour := 16.5
	if env and "hour" in env:
		hour = float(env.get("hour"))
	var night := AirportLights.night_factor(hour)
	if _lights_mat:
		var vp := get_viewport()
		if vp:
			_lights_mat.set_shader_parameter("viewport_h", vp.get_visible_rect().size.y * vp.scaling_3d_scale)
	if not force and absf(night - _night) < 0.005:
		return
	_night = night
	if _lights_mat:
		_lights_mat.set_shader_parameter("lights", night)
	if _glow_mat:
		_glow_mat.set_shader_parameter("lights", night)
	for l in _floods:
		l.visible = night > 0.15
		l.light_energy = 2.2 * smoothstep(0.15, 0.8, night)
