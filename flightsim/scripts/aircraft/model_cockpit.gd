extends RefCounted
## Cockpit interior: floor, firewall, instrument panel with shader-drawn gauges, glare shield,
## avionics stack, yokes, throttle/mixture, seats, armrests and rudder pedals.
## The cabin walls/headliner are the back faces of the fuselage shell (paint shader draws
## them in the interior colour), so only the furniture is built here.

const ID := preload("res://scripts/aircraft/model_ids.gd")
const MB := preload("res://scripts/aircraft/model_mesh_builder.gd")
const AF := preload("res://scripts/aircraft/model_airframe.gd")

const PANEL := Color(0.19, 0.19, 0.20)
const PANEL_LOW := Color(0.36, 0.34, 0.31)
const GLARE := Color(0.05, 0.05, 0.055)
const CARPET := Color(0.17, 0.17, 0.19)
const SEAT := Color(0.33, 0.29, 0.25)
const SEAT_DARK := Color(0.22, 0.2, 0.18)
const TRIM := Color(0.46, 0.43, 0.39)
const LINING := Color(0.60, 0.53, 0.44)
const BEZEL := Color(0.05, 0.05, 0.055)
const BLACK := Color(0.03, 0.03, 0.03)
const RADIO := Color(0.07, 0.07, 0.075)
const CHROME := Color(0.8, 0.8, 0.82)

const PANEL_Z := -1.125        # front face of the instrument panel (facing the pilot)

# Gauge ids (UV2.x on the gauge surface; see aircraft_gauges.gdshader).
const G_ASI := 1
const G_AI := 2
const G_ALT := 3
const G_TC := 4
const G_HI := 5
const G_VSI := 6
const G_TACH := 7
const G_FUEL := 8
const G_OIL := 9
const G_CLOCK := 10
const G_RADIO := 11

var b: MB
var af: AF


func build(builder: MB, rest: Array[Transform3D], airframe: AF) -> void:
	b = builder
	af = airframe
	b.bone = ID.B_ROOT
	b.flag = 0.0
	b.surface(ID.S_INTERIOR)
	_floor_and_firewall()
	_panel()
	_seats()
	_side_trim()
	_pillars()
	_yokes(rest)
	_throttle(rest)
	b.bone = ID.B_ROOT
	b.surface(ID.S_PAINT)


func _floor_and_firewall() -> void:
	var rows: Array = []
	var nrm: Array = []
	var cols: Array = []
	for z: float in [-1.32, -1.1, -0.8, -0.4, 0.0, 0.4, 0.8, 1.2, 1.6]:
		var hx := af.fuselage_side_x(z, -0.57) - 0.01
		rows.append(PackedVector3Array([Vector3(-hx, -0.57, z), Vector3(hx, -0.57, z)]))
		nrm.append(PackedVector3Array([Vector3.UP, Vector3.UP]))
		cols.append(CARPET)
	b.grid(rows, false, cols, nrm)
	# Firewall below the panel (hides the empty engine bay).
	var fw: Array = []
	var fn: Array = []
	var fc: Array = []
	for y: float in [-0.57, -0.4, -0.2]:
		var hx2 := af.fuselage_side_x(-1.32, y) - 0.01
		fw.append(PackedVector3Array([Vector3(-hx2, y, -1.32), Vector3(hx2, y, -1.32)]))
		fn.append(PackedVector3Array([Vector3.BACK, Vector3.BACK]))
		fc.append(PANEL_LOW)
	b.grid(fw, false, fc, fn)
	# Rudder pedals.
	for x: float in [-0.36, -0.20, 0.20, 0.36]:
		b.box(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-25.0)), Vector3(x, -0.44, -1.17)),
			Vector3(0.07, 0.11, 0.02), BLACK)
		b.box(Transform3D(Basis.IDENTITY, Vector3(x, -0.36, -1.24)), Vector3(0.02, 0.02, 0.14), BLACK)


func _panel() -> void:
	# Panel face following the cabin cross-section (wall to wall), beige lower strip.
	var rows: Array = []
	var nrm: Array = []
	var cols: Array = []
	for y: float in [-0.26, -0.175, -0.17, -0.08, 0.02, 0.12, 0.2, 0.24, 0.262]:
		var hx := af.fuselage_side_x(PANEL_Z - 0.03, y) - 0.006
		rows.append(PackedVector3Array([Vector3(-hx, y, PANEL_Z), Vector3(hx, y, PANEL_Z)]))
		nrm.append(PackedVector3Array([Vector3.BACK, Vector3.BACK]))
		cols.append(PANEL_LOW if y < -0.172 else PANEL)
	b.grid(rows, false, cols, nrm)
	# Glare shield: rounded lip over the panel, running back to the windscreen base.
	var gl: Array = []
	var gn: Array = []
	var gc: Array = []
	for k in 6:
		var a := PI * 0.5 * float(k) / 5.0
		var y := 0.262 + sin(a) * 0.035
		var z := PANEL_Z + cos(a) * 0.05
		var ghx := af.fuselage_side_x(z - 0.03, y) - 0.006
		gl.append(PackedVector3Array([Vector3(-ghx, y, z), Vector3(ghx, y, z)]))
		var n := Vector3(0.0, sin(a), cos(a)).normalized()
		gn.append(PackedVector3Array([n, n]))
		gc.append(GLARE)
	for z2: float in [-1.18, -1.24]:
		var ghx2 := af.fuselage_side_x(z2, 0.297) - 0.006
		gl.append(PackedVector3Array([Vector3(-ghx2, 0.297, z2), Vector3(ghx2, 0.297, z2)]))
		gn.append(PackedVector3Array([Vector3.UP, Vector3.UP]))
		gc.append(GLARE)
	b.grid(gl, false, gc, gn)
	# Magnetic compass on the glare shield.
	b.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.322, -1.12)), Vector3(0.06, 0.05, 0.05), BLACK)
	b.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.33, -1.094)), Vector3(0.04, 0.02, 0.002),
		Color(0.85, 0.82, 0.7))
	# Avionics stack: four boxes with displays and knobs.
	var stack_x := 0.05
	for k in 4:
		var y := 0.215 - 0.068 * float(k)
		b.box(Transform3D(Basis.IDENTITY, Vector3(stack_x, y, PANEL_Z + 0.004)), Vector3(0.165, 0.058, 0.012), RADIO)
		for kx: float in [-0.065, 0.065]:
			b.box(Transform3D(Basis.IDENTITY, Vector3(stack_x + kx, y - 0.008, PANEL_Z + 0.016)),
				Vector3(0.014, 0.014, 0.014), Color(0.2, 0.2, 0.21))
	# Switch row and circuit breakers along the bottom of the panel.
	for k in 8:
		b.box(Transform3D(Basis.IDENTITY, Vector3(-0.44 + 0.03 * float(k), -0.15, PANEL_Z + 0.008)),
			Vector3(0.012, 0.025, 0.016), Color(0.75, 0.12, 0.1) if k < 2 else Color(0.8, 0.8, 0.78))
	for k in 6:
		b.box(Transform3D(Basis.IDENTITY, Vector3(0.22 + 0.035 * float(k), -0.13, PANEL_Z + 0.006)),
			Vector3(0.016, 0.016, 0.012), BLACK)
	# Gauges (one quad each, drawn by the gauge shader).
	b.surface(ID.S_GAUGES)
	var gz := PANEL_Z + 0.002
	_gauge(G_ASI, Vector3(-0.40, 0.17, gz), 0.088)
	_gauge(G_AI, Vector3(-0.30, 0.17, gz), 0.088)
	_gauge(G_ALT, Vector3(-0.20, 0.17, gz), 0.088)
	_gauge(G_TC, Vector3(-0.40, 0.07, gz), 0.088)
	_gauge(G_HI, Vector3(-0.30, 0.07, gz), 0.088)
	_gauge(G_VSI, Vector3(-0.20, 0.07, gz), 0.088)
	_gauge(G_FUEL, Vector3(-0.42, -0.035, gz), 0.058)
	_gauge(G_TACH, Vector3(-0.30, -0.035, gz), 0.078)
	_gauge(G_OIL, Vector3(-0.18, -0.035, gz), 0.058)
	_gauge(G_CLOCK, Vector3(0.25, 0.16, gz), 0.07)
	_gauge(G_OIL, Vector3(0.35, 0.16, gz), 0.058, 0.5)
	_gauge(G_FUEL, Vector3(0.25, 0.06, gz), 0.058, 0.5)
	for k in 4:
		var y := 0.215 - 0.068 * float(k)
		_rect_gauge(G_RADIO, Vector3(stack_x, y + 0.008, PANEL_Z + 0.0115), Vector2(0.10, 0.025),
			float(k) * 0.25)
	b.surface(ID.S_INTERIOR)


func _gauge(id: int, c: Vector3, size: float, variant: float = 0.0) -> void:
	_rect_gauge(id, c, Vector2(size, size), variant)
	# Raised round bezel so the instruments sit in the panel instead of being painted on.
	var s := b._s
	b.surface(ID.S_INTERIOR)
	var ring := PackedVector3Array()
	var ra := PackedFloat32Array()
	var rb := PackedFloat32Array()
	var r := size * 0.5 + 0.004
	for k in 17:
		var a := TAU * float(k) / 16.0
		ring.append(c + Vector3(cos(a) * r, sin(a) * r, 0.004))
		ra.append(0.0055)
		rb.append(0.0055)
	b.tube(ring, ra, rb, 5, Vector3.BACK, false, BEZEL)
	b.surface(s)


func _rect_gauge(id: int, c: Vector3, size: Vector2, variant: float) -> void:
	b.flag = float(id)
	var col := Color(variant, 0.0, 0.0)
	var h := size * 0.5
	var n := Vector3.BACK
	var v0 := b.vertex(c + Vector3(-h.x, h.y, 0.0), n, col, Vector2(0, 0))
	var v1 := b.vertex(c + Vector3(h.x, h.y, 0.0), n, col, Vector2(1, 0))
	var v2 := b.vertex(c + Vector3(h.x, -h.y, 0.0), n, col, Vector2(1, 1))
	var v3 := b.vertex(c + Vector3(-h.x, -h.y, 0.0), n, col, Vector2(0, 1))
	b.quad(v0, v1, v2, v3)
	b.flag = 0.0


func _seat(x: float, z_rear: float, width: float) -> void:
	var cush := Transform3D(Basis(Vector3.RIGHT, deg_to_rad(6.0)), Vector3(x, -0.43, z_rear - 0.24))
	b.box(cush, Vector3(width, 0.10, 0.48), SEAT)
	var back_basis := Basis(Vector3.RIGHT, deg_to_rad(12.0))
	var base := Vector3(x, -0.38, z_rear)
	b.box(Transform3D(back_basis, base + back_basis * Vector3(0.0, 0.31, 0.04)), Vector3(width, 0.62, 0.09), SEAT)
	b.box(Transform3D(back_basis, base + back_basis * Vector3(0.0, 0.70, 0.05)), Vector3(width * 0.55, 0.14, 0.08),
		SEAT_DARK)
	# Seat frame / rails.
	b.box(Transform3D(Basis.IDENTITY, Vector3(x, -0.52, z_rear - 0.22)), Vector3(width * 0.8, 0.09, 0.40), BLACK)


func _seats() -> void:
	_seat(-0.27, -0.41, 0.44)
	_seat(0.27, -0.41, 0.44)
	_seat(0.0, 0.95, 0.96)


func _side_trim() -> void:
	for sgn: float in [-1.0, 1.0]:
		var wx := af.fuselage_side_x(-0.25, -0.05)
		b.box(Transform3D(Basis.IDENTITY, Vector3(sgn * (wx - 0.035), -0.05, -0.22)), Vector3(0.05, 0.05, 0.55), TRIM)
		b.box(Transform3D(Basis.IDENTITY, Vector3(sgn * (wx - 0.045), 0.0, 0.05)), Vector3(0.02, 0.03, 0.10), CHROME)


## Moulded trim over the windscreen (A) pillars and along the roof edge: rounded, lit
## pieces so the pillars read as solid parts rather than flat cut-outs of the lining.
func _pillars() -> void:
	for sgn: float in [-1.0, 1.0]:
		var path := PackedVector3Array()
		var ra := PackedFloat32Array()
		var rb := PackedFloat32Array()
		for j in range(AF.JS + 1, AF.JR + 2):
			var t := clampf(float(j - AF.JS) / float(AF.JR - AF.JS), 0.0, 1.0)
			var z := lerpf(-0.965, -0.475, t)
			var sp := af._sec(z)
			var p: Vector3 = af._sec_point(z, sp, af._row_theta(j, z, sp))
			var inward := Vector3(-p.x, (sp[5] - p.y) * 0.4, 0.0).normalized()
			path.append(Vector3(sgn * p.x, p.y, p.z) + Vector3(sgn * inward.x, inward.y, 0.0) * 0.012)
			ra.append(0.034)
			rb.append(0.016)
		b.tube(path, ra, rb, 8, Vector3(0.0, 0.0, -1.0), true, LINING)


func _yokes(rest: Array[Transform3D]) -> void:
	for side: float in [-1.0, 1.0]:
		var x := 0.30 * side if side < 0.0 else 0.28
		var bone := ID.B_YOKE_L if side < 0.0 else ID.B_YOKE_R
		var pivot := Vector3(x, 0.03, -0.82)
		rest[bone] = Transform3D(Basis.IDENTITY, pivot)
		b.bone = bone
		b.surface(ID.S_METAL)
		b.tube(PackedVector3Array([Vector3(x, 0.03, PANEL_Z - 0.06), Vector3(x, 0.03, -0.84)]),
			PackedFloat32Array([0.011, 0.011]), PackedFloat32Array([0.011, 0.011]), 8, Vector3.UP, true, CHROME)
		b.surface(ID.S_INTERIOR)
		b.box(Transform3D(Basis.IDENTITY, pivot), Vector3(0.07, 0.05, 0.04), BLACK)
		b.box(Transform3D(Basis.IDENTITY, pivot + Vector3(0.0, 0.0, 0.021)), Vector3(0.045, 0.03, 0.002),
			Color(0.55, 0.5, 0.42))
		# Ram's-horn handles.
		var bar := [Vector3(-0.13, 0.005, 0.0), Vector3(-0.035, -0.012, 0.0), Vector3(0.035, -0.012, 0.0),
			Vector3(0.13, 0.005, 0.0)]
		var path := PackedVector3Array()
		for p in bar:
			path.append(pivot + p)
		b.tube(path, PackedFloat32Array([0.014, 0.014, 0.014, 0.014]), PackedFloat32Array([0.012, 0.012, 0.012, 0.012]),
			8, Vector3.UP, true, BLACK)
		for gx: float in [-0.13, 0.13]:
			var g0 := pivot + Vector3(gx, 0.0, 0.0)
			var grip := PackedVector3Array([g0, g0 + Vector3(signf(gx) * 0.012, 0.05, 0.005),
				g0 + Vector3(signf(gx) * 0.005, 0.10, 0.012)])
			b.tube(grip, PackedFloat32Array([0.016, 0.017, 0.015]), PackedFloat32Array([0.018, 0.019, 0.017]),
				8, Vector3.BACK, true, BLACK)
	b.bone = ID.B_ROOT


func _throttle(rest: Array[Transform3D]) -> void:
	var base := Vector3(0.05, -0.10, PANEL_Z)
	rest[ID.B_THROTTLE] = Transform3D(Basis.IDENTITY, base)
	b.bone = ID.B_THROTTLE
	b.surface(ID.S_METAL)
	b.tube(PackedVector3Array([base + Vector3(0, 0, -0.01), base + Vector3(0, 0, 0.06)]),
		PackedFloat32Array([0.005, 0.005]), PackedFloat32Array([0.005, 0.005]), 6, Vector3.UP, false, CHROME)
	b.surface(ID.S_INTERIOR)
	b.ellipsoid(base + Vector3(0, 0, 0.068), Vector3(0.019, 0.019, 0.014), 10, 6, BLACK)
	b.bone = ID.B_ROOT
	# Mixture (red) and carb heat (grey) knobs, fixed.
	for k in [[0.10, Color(0.7, 0.08, 0.06)], [0.0, Color(0.55, 0.55, 0.55)]]:
		var p := Vector3(float(k[0]), -0.10, PANEL_Z + 0.03)
		b.surface(ID.S_METAL)
		b.tube(PackedVector3Array([p + Vector3(0, 0, -0.03), p]), PackedFloat32Array([0.004, 0.004]),
			PackedFloat32Array([0.004, 0.004]), 6, Vector3.UP, false, CHROME)
		b.surface(ID.S_INTERIOR)
		b.ellipsoid(p + Vector3(0, 0, 0.008), Vector3(0.014, 0.014, 0.01), 10, 5, k[1])
