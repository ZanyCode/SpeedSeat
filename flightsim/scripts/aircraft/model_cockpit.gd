extends RefCounted
## Cockpit interior of the C172-style trainer: carpet, firewall, full-width instrument panel
## (face textured from cockpit_atlas.png by planar projection), stitched glare shield, avionics
## stack with knobs and buttons, live gauges, yokes, throttle quadrant, flap switch, trim wheel,
## fuel selector, seats, door cards, A/B-pillar trim, compass, sun visors, a headset and a
## checklist. The cabin walls / headliner are the back faces of the fuselage shell (the paint
## shader draws them as lining), so only the furniture is built here.
##
## Everything goes into the S_INTERIOR / S_GAUGES surfaces, which cessna_model.gd renders as a
## separate mesh that does not cast shadows. UV2.x on S_INTERIOR selects the material in
## aircraft_interior.gdshader (M_* below). Panel layout constants mirror
## assets/aircraft/src/gen_textures.py (the atlas is drawn from the same numbers).

const ID := preload("res://scripts/aircraft/model_ids.gd")
const MB := preload("res://scripts/aircraft/model_mesh_builder.gd")
const AF := preload("res://scripts/aircraft/model_airframe.gd")

# Material ids (UV2.x on S_INTERIOR), see aircraft_interior.gdshader.
const M_PLASTIC := 0.0
const M_PANEL := 1.0
const M_LEATHER := 2.0
const M_FABRIC := 3.0
const M_CARPET := 4.0
const M_VINYL := 5.0
const M_METAL := 6.0
const M_RUBBER := 7.0
const M_DECAL := 8.0
const M_HEADLINER := 9.0

const PANEL := Color(0.23, 0.235, 0.25)
const GLARE := Color(0.075, 0.075, 0.08)
const CARPET := Color(0.20, 0.20, 0.22)
const SEAT := Color(0.27, 0.26, 0.25)
const SEAT_INSERT := Color(0.44, 0.41, 0.36)
const VINYL := Color(0.50, 0.48, 0.45)
const VINYL_DARK := Color(0.20, 0.205, 0.215)
const BLACK := Color(0.035, 0.035, 0.038)
const RUBBER := Color(0.05, 0.05, 0.052)
const RADIO := Color(0.06, 0.06, 0.065)
const KNOB := Color(0.09, 0.09, 0.095)
const CHROME := Color(0.82, 0.82, 0.84)
const ALU := Color(0.62, 0.63, 0.65)
const WHITE := Color(0.88, 0.88, 0.85)
const RED := Color(0.70, 0.07, 0.05)

const PANEL_Z := -1.125        # front face of the instrument panel (facing the pilot)
const PANEL_TOP := 0.258
const PANEL_BOTTOM := -0.27
const FLOOR_Y := -0.57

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
const G_EGT := 10
const G_VAC := 11
const G_CLOCK := 12
const G_VOR := 13
const G_ADF := 14
const G_COMPASS := 15

# Layout (mirrors gen_textures.py): [gauge id, x, y, dial size].
const GAUGES := [
	[G_ASI, -0.41, 0.17, 0.084], [G_AI, -0.31, 0.17, 0.084], [G_ALT, -0.21, 0.17, 0.084],
	[G_TC, -0.41, 0.07, 0.084], [G_HI, -0.31, 0.07, 0.084], [G_VSI, -0.21, 0.07, 0.084],
	[G_VOR, -0.11, 0.17, 0.072], [G_VOR, -0.11, 0.07, 0.072],
	[G_TACH, -0.415, -0.055, 0.072], [G_FUEL, -0.205, -0.055, 0.054], [G_OIL, -0.135, -0.055, 0.054],
	[G_CLOCK, -0.49, 0.115, 0.05], [G_VAC, -0.49, 0.045, 0.046],
	[G_EGT, 0.245, 0.175, 0.058], [G_ADF, 0.335, 0.175, 0.064],
]
const STACK_X := 0.055
const STACK_W := 0.178
const RADIOS := [["AUDIO", 0.236, 0.026], ["NAVCOM1", 0.192, 0.052], ["NAVCOM2", 0.136, 0.052],
	["XPDR", 0.088, 0.038], ["AP", 0.046, 0.038]]
const SWITCH_Y := -0.145
const SWITCH_X: PackedFloat32Array = [-0.485, -0.465, -0.435, -0.395, -0.365, -0.335, -0.305, -0.275,
	-0.245, -0.215]
const CB_Y := -0.205
const IGNITION := Vector2(-0.495, -0.215)
const THROTTLE := Vector2(0.015, -0.105)
const MIXTURE := Vector2(0.095, -0.105)
const FLAP_SW := Vector2(0.175, -0.115)
const FUEL_SHUTOFF := Vector2(0.055, -0.215)
const PARK_BRAKE := Vector2(-0.115, -0.225)
const PRIMER := Vector2(-0.06, -0.215)
const YOKE_Y := 0.0
const YOKE_Z := -0.93          # hub position at neutral elevator
const YOKE_X: PackedFloat32Array = [-0.30, 0.28]

# Explicit-UV decals in the lower part of cockpit_atlas.png (pixel rects in a 2048 atlas).
const ATLAS_CHECKLIST := Rect2(16, 1104, 420, 600)
const ATLAS_EMBLEM := Rect2(460, 1104, 256, 128)
const ATLAS_FUEL_SEL := Rect2(740, 1104, 256, 256)
const ATLAS_TRIM := Rect2(1020, 1104, 64, 256)
const ATLAS_COMPASS_CARD := Rect2(1100, 1104, 256, 128)
const ATLAS_DOOR := Rect2(1380, 1104, 256, 96)
const ATLAS_HEADSET := Rect2(1660, 1104, 128, 128)

var b: MB
var af: AF


func build(builder: MB, rest: Array[Transform3D], airframe: AF) -> void:
	b = builder
	af = airframe
	b.bone = ID.B_ROOT
	b.flag = M_PLASTIC
	b.surface(ID.S_INTERIOR)
	_floor_and_firewall()
	_panel()
	_glare_shield()
	_avionics()
	_panel_controls()
	_gauges()
	_pedestal()
	_seats()
	_headset()
	_doors()
	_pillars()
	_compass()
	_visors()
	_yokes(rest)
	_throttle(rest)
	b.bone = ID.B_ROOT
	b.flag = 0.0
	b.surface(ID.S_PAINT)


# =============================================================================================
# Helpers
# =============================================================================================

## Rounded box (superquadric) in frame xf with full size `size`; e < 1 rounds the edges
## (0.2 = nearly a box, 1 = ellipsoid). Smooth normals.
func pillow(xf: Transform3D, size: Vector3, e: float, col: Color, nu: int = 14, nv: int = 9) -> void:
	var rows: Array = []
	var cols: Array = []
	var h := size * 0.5
	for i in nv + 1:
		var phi := -PI * 0.5 + PI * float(i) / float(nv)
		var ring := PackedVector3Array()
		for j in nu:
			var th := TAU * float(j) / float(nu)
			var cp := cos(phi)
			var x := _spow(cp, e) * _spow(cos(th), e)
			var z := _spow(cp, e) * _spow(sin(th), e)
			var y := _spow(sin(phi), e)
			ring.append(xf * Vector3(x * h.x, y * h.y, z * h.z))
		rows.append(ring)
		cols.append(col)
	b.grid(rows, true, cols)


static func _spow(v: float, e: float) -> float:
	return signf(v) * pow(absf(v), e)


## Cylinder / knob along `axis` from `base` (length `len`, radius r) with a closed front cap.
func knob(base: Vector3, axis: Vector3, r: float, len: float, col: Color, segs: int = 10,
		taper: float = 0.92) -> void:
	var prof := PackedVector2Array([Vector2(0.0, r), Vector2(len * 0.85, r * taper),
		Vector2(len, r * taper * 0.85)])
	b.revolve(base, axis, Vector3.UP if absf(axis.y) < 0.9 else Vector3.BACK, prof, segs, col)
	var ring := PackedVector3Array()
	var a := axis.normalized()
	var u := (Vector3.UP if absf(a.y) < 0.9 else Vector3.BACK)
	u = (u - a * u.dot(a)).normalized()
	var w := a.cross(u)
	for k in segs:
		var th := TAU * float(k) / float(segs)
		ring.append(base + a * len + (u * cos(th) + w * sin(th)) * r * taper * 0.85)
	b.fan(ring, base + a * len, a, col)


## Flat quad with explicit atlas UVs (decal). Corners: c +- right*w/2 +- up*h/2.
func decal(c: Vector3, right: Vector3, up: Vector3, w: float, h: float, rect: Rect2) -> void:
	var f := b.flag
	b.flag = M_DECAL
	var n := right.cross(up).normalized()
	var u0 := rect.position / 2048.0
	var u1 := (rect.position + rect.size) / 2048.0
	var hw := right.normalized() * (w * 0.5)
	var hh := up.normalized() * (h * 0.5)
	var v0 := b.vertex(c - hw + hh, n, Color.WHITE, Vector2(u0.x, u0.y))
	var v1 := b.vertex(c + hw + hh, n, Color.WHITE, Vector2(u1.x, u0.y))
	var v2 := b.vertex(c + hw - hh, n, Color.WHITE, Vector2(u1.x, u1.y))
	var v3 := b.vertex(c - hw - hh, n, Color.WHITE, Vector2(u0.x, u1.y))
	b.quad(v0, v1, v2, v3)
	b.flag = f


## Interior half width of the cabin at (z, y), slightly inside the shell.
func wall_x(z: float, y: float, inset: float = 0.006) -> float:
	return af.fuselage_side_x(z, y) - inset


# =============================================================================================
# Floor, firewall, pedals
# =============================================================================================

func _floor_and_firewall() -> void:
	b.flag = M_CARPET
	var rows: Array = []
	var nrm: Array = []
	var cols: Array = []
	for z: float in [-1.32, -1.1, -0.8, -0.4, 0.0, 0.4, 0.8, 1.2, 1.6]:
		var hx := wall_x(z, FLOOR_Y, 0.01)
		var row := PackedVector3Array()
		var nr := PackedVector3Array()
		for k in 7:
			var x := lerpf(-hx, hx, float(k) / 6.0)
			# Carpet rises a little towards the walls.
			var y := FLOOR_Y + 0.03 * pow(absf(x) / hx, 6.0)
			row.append(Vector3(x, y, z))
			nr.append(Vector3.UP)
		rows.append(row)
		nrm.append(nr)
		cols.append(CARPET)
	b.grid(rows, false, cols, nrm)
	# Firewall / kick panels below the panel (hide the engine bay), vinyl, sloping forward.
	b.flag = M_VINYL
	var fw: Array = []
	var fn: Array = []
	var fc: Array = []
	for k in 4:
		var y := lerpf(FLOOR_Y, PANEL_BOTTOM - 0.02, float(k) / 3.0)
		var z := lerpf(-1.32, PANEL_Z - 0.05, float(k) / 3.0)
		var hx2 := wall_x(z, y, 0.01)
		fw.append(PackedVector3Array([Vector3(-hx2, y, z), Vector3(hx2, y, z)]))
		var n := Vector3(0.0, 0.35, 1.0).normalized()
		fn.append(PackedVector3Array([n, n]))
		fc.append(VINYL_DARK)
	b.grid(fw, false, fc, fn)
	# Rudder pedals with toe brakes on bent arms.
	b.flag = M_METAL
	for x: float in [-0.36, -0.20, 0.20, 0.36]:
		var top := Vector3(x, -0.30, -1.22)
		var pad := Vector3(x, -0.43, -1.16)
		b.tube(PackedVector3Array([top, top.lerp(pad, 0.5) + Vector3(0, 0, 0.01), pad]),
			PackedFloat32Array([0.009, 0.009, 0.009]), PackedFloat32Array([0.009, 0.009, 0.009]), 6,
			Vector3.RIGHT, true, ALU)
		b.flag = M_RUBBER
		var pb := Basis(Vector3.RIGHT, deg_to_rad(-28.0))
		pillow(Transform3D(pb, pad + Vector3(0, -0.01, 0.012)), Vector3(0.075, 0.115, 0.018), 0.25, BLACK, 10, 5)
		# Toe-brake cylinder.
		b.flag = M_METAL
		b.tube(PackedVector3Array([pad + Vector3(0.0, 0.03, -0.03), Vector3(x, -0.28, -1.30)]),
			PackedFloat32Array([0.008, 0.008]), PackedFloat32Array([0.008, 0.008]), 6, Vector3.RIGHT, true,
			Color(0.3, 0.3, 0.32))
	b.flag = M_PLASTIC


# =============================================================================================
# Instrument panel
# =============================================================================================

func _panel() -> void:
	# Face following the cabin cross-section (wall to wall), textured by atlas projection.
	b.flag = M_PANEL
	var rows: Array = []
	var nrm: Array = []
	var cols: Array = []
	var ys: PackedFloat32Array = [PANEL_BOTTOM, -0.22, -0.16, -0.10, -0.04, 0.02, 0.08, 0.14, 0.19, 0.23, PANEL_TOP]
	for y in ys:
		var hx := wall_x(PANEL_Z - 0.03, y)
		var row := PackedVector3Array()
		var nr := PackedVector3Array()
		for k in 9:
			row.append(Vector3(lerpf(-hx, hx, float(k) / 8.0), y, PANEL_Z))
			nr.append(Vector3.BACK)
		rows.append(row)
		nrm.append(nr)
		cols.append(PANEL)
	b.grid(rows, false, cols, nrm)
	# Side returns: the panel wraps back to the cabin wall so it never floats.
	b.flag = M_PLASTIC
	for sgn: float in [-1.0, 1.0]:
		var sr: Array = []
		var sc: Array = []
		for y in ys:
			var x0 := sgn * wall_x(PANEL_Z - 0.03, y)
			var x1 := sgn * wall_x(-1.0, y, 0.004)
			sr.append(PackedVector3Array([Vector3(x0, y, PANEL_Z), Vector3(x1, y, -1.0)]))
			sc.append(PANEL * 0.8)
		b.grid(sr, false, sc, [], false, sgn > 0.0)
	# Bottom ledge (rounded lower edge of the panel).
	var lr: Array = []
	var lc: Array = []
	for k in 4:
		var a := PI * 0.5 * float(k) / 3.0
		var y := PANEL_BOTTOM + 0.012 - sin(a) * 0.012
		var z := PANEL_Z + 0.012 - cos(a) * 0.012 + 0.012 * float(k == 0)
		var hx := wall_x(PANEL_Z - 0.03, y)
		lr.append(PackedVector3Array([Vector3(-hx, y, PANEL_Z + (0.0 if k == 0 else z - PANEL_Z)),
			Vector3(hx, y, PANEL_Z + (0.0 if k == 0 else z - PANEL_Z))]))
		lc.append(PANEL * 0.7)
	var hxb := wall_x(PANEL_Z - 0.03, PANEL_BOTTOM - 0.012)
	lr.append(PackedVector3Array([Vector3(-hxb, PANEL_BOTTOM - 0.012, PANEL_Z - 0.10),
		Vector3(hxb, PANEL_BOTTOM - 0.012, PANEL_Z - 0.10)]))
	lc.append(PANEL * 0.5)
	b.grid(lr, false, lc, [], false, true)
	b.flag = M_PLASTIC


func _glare_shield() -> void:
	# Profile (y, z, stitch coordinate) from under the lip, round padded nose, top surface
	# forward to the windscreen base. Leather with a double stitch row along the nose.
	var prof: Array = []
	prof.append([0.236, PANEL_Z + 0.002, -1.0])
	prof.append([0.240, PANEL_Z + 0.046, -0.5])
	for k in 9:
		var a := -PI * 0.5 + PI * float(k) / 8.0
		var r := 0.024
		prof.append([0.264 + sin(a) * r, PANEL_Z + 0.050 + cos(a) * r, float(k) / 8.0])
	prof.append([0.291, PANEL_Z + 0.02, 1.3])
	prof.append([0.298, PANEL_Z - 0.03, 2.0])
	prof.append([0.303, -1.20, 2.0])
	prof.append([0.300, -1.26, 2.0])
	var rows: Array = []
	var cols: Array = []
	for pr in prof:
		var y: float = pr[0]
		var z: float = pr[1]
		var hx := wall_x(z - 0.012, y, 0.004)
		var row := PackedVector3Array()
		var rc := PackedColorArray()
		for k in 13:
			var t := float(k) / 12.0
			var x := lerpf(-hx, hx, t)
			# Slight crown in the middle of the top surface.
			var crown := 0.006 * (1.0 - pow(2.0 * t - 1.0, 2.0)) * clampf(float(pr[2]) - 1.0, 0.0, 1.0)
			row.append(Vector3(x, y + crown, z))
			rc.append(Color(GLARE.r, GLARE.g, GLARE.b, float(pr[2])))
		rows.append(row)
		cols.append(rc)
	b.flag = M_LEATHER
	b.grid(rows, false, cols, [], false, true)
	b.flag = M_PLASTIC


func _avionics() -> void:
	var x0 := STACK_X - STACK_W * 0.5
	# Recessed stack opening: dark surround.
	b.flag = M_PANEL
	for r in RADIOS:
		var y: float = r[1]
		var h: float = r[2]
		b.box(Transform3D(Basis.IDENTITY, Vector3(STACK_X, y, PANEL_Z + 0.004)), Vector3(STACK_W - 0.002, h - 0.0025, 0.008),
			RADIO)
		var name: String = r[0]
		var fz := PANEL_Z + 0.008
		match name:
			"AUDIO":
				for k in 9:
					var bx := x0 + 0.016 + k * 0.0165
					b.box(Transform3D(Basis.IDENTITY, Vector3(bx, y + 0.00075, fz + 0.0015)), Vector3(0.0128, 0.0088, 0.003),
						KNOB)
				_knob2(Vector2(x0 + 0.166, y), fz, 0.0055, 0.004)
			"NAVCOM1", "NAVCOM2":
				_knob2(Vector2(x0 + 0.169, y - 0.006), fz, 0.0078, 0.0052)
				_knob2(Vector2(x0 + 0.087, y - 0.016), fz, 0.0042, 0.0)
				for bx: float in [x0 + 0.046, x0 + 0.127]:
					b.box(Transform3D(Basis.IDENTITY, Vector3(bx, y - 0.0178, fz + 0.0015)), Vector3(0.01, 0.0065, 0.003), KNOB)
			"XPDR":
				for k in 4:
					_knob2(Vector2(x0 + 0.098 + k * 0.016, y - 0.0035), fz, 0.0048, 0.0)
				_knob2(Vector2(x0 + 0.165, y + 0.004), fz, 0.0062, 0.0)
				b.box(Transform3D(Basis.IDENTITY, Vector3(x0 + 0.016, y - 0.008, fz + 0.0015)), Vector3(0.012, 0.008, 0.003), KNOB)
			"AP":
				for k in 8:
					var bx2 := x0 + 0.02 + k * 0.0185
					b.box(Transform3D(Basis.IDENTITY, Vector3(bx2, y - 0.0107, fz + 0.0015)), Vector3(0.0144, 0.0075, 0.003),
						KNOB)
	b.flag = M_PLASTIC


## Concentric radio knob pair (outer radius r0, inner r1; r1 = 0 for a single knob).
func _knob2(p: Vector2, z: float, r0: float, r1: float) -> void:
	var f := b.flag
	b.flag = M_RUBBER
	knob(Vector3(p.x, p.y, z), Vector3.BACK, r0, 0.008, KNOB, 12)
	if r1 > 0.0:
		knob(Vector3(p.x, p.y, z + 0.008), Vector3.BACK, r1, 0.008, KNOB, 10)
	b.flag = f


func _panel_controls() -> void:
	var fz := PANEL_Z
	# Rocker switches (master: red split rocker).
	for k in SWITCH_X.size():
		var x := SWITCH_X[k]
		var col := RED if k < 2 else Color(0.11, 0.11, 0.115)
		var bs := Basis(Vector3.RIGHT, deg_to_rad(-12.0 if k % 3 != 1 else 10.0))
		b.flag = M_PLASTIC
		pillow(Transform3D(bs, Vector3(x, SWITCH_Y, fz + 0.006)), Vector3(0.0125, 0.022, 0.012), 0.3, col, 8, 4)
	# Circuit breakers: black collar and white button.
	for k in 9:
		var p := Vector3(-0.42 + 0.026 * k, CB_Y, fz)
		b.flag = M_PLASTIC
		knob(p, Vector3.BACK, 0.0058, 0.004, BLACK, 8)
		knob(p + Vector3(0, 0, 0.004), Vector3.BACK, 0.0035, 0.005, WHITE, 8)
	# Ignition switch with key.
	var ig := Vector3(IGNITION.x, IGNITION.y, fz)
	b.flag = M_METAL
	knob(ig, Vector3.BACK, 0.013, 0.006, Color(0.55, 0.55, 0.57), 14)
	b.box(Transform3D(Basis(Vector3.BACK, deg_to_rad(30.0)), ig + Vector3(0, 0, 0.018)), Vector3(0.006, 0.026, 0.0025),
		Color(0.75, 0.68, 0.45))
	b.flag = M_PLASTIC
	pillow(Transform3D(Basis(Vector3.BACK, deg_to_rad(30.0)), ig + Vector3(-0.008, 0.012, 0.02)),
		Vector3(0.016, 0.022, 0.006), 0.4, BLACK, 8, 4)
	# Fuel shut-off (red), primer, parking brake T-handle.
	b.flag = M_PLASTIC
	knob(Vector3(FUEL_SHUTOFF.x, FUEL_SHUTOFF.y, fz), Vector3.BACK, 0.010, 0.016, RED, 12)
	b.flag = M_METAL
	knob(Vector3(PRIMER.x, PRIMER.y, fz), Vector3.BACK, 0.004, 0.012, CHROME, 8)
	b.flag = M_PLASTIC
	knob(Vector3(PRIMER.x, PRIMER.y, fz + 0.012), Vector3.BACK, 0.008, 0.008, BLACK, 10)
	b.flag = M_METAL
	var pb := Vector3(PARK_BRAKE.x, PARK_BRAKE.y, fz)
	b.tube(PackedVector3Array([pb, pb + Vector3(0, 0, 0.03)]), PackedFloat32Array([0.004, 0.004]),
		PackedFloat32Array([0.004, 0.004]), 6, Vector3.UP, false, CHROME)
	b.flag = M_PLASTIC
	b.tube(PackedVector3Array([pb + Vector3(-0.02, 0, 0.032), pb + Vector3(0.02, 0, 0.032)]),
		PackedFloat32Array([0.006, 0.006]), PackedFloat32Array([0.006, 0.006]), 8, Vector3.UP, true, RED)
	# Flap switch: white flap-shaped lever in its slot.
	var fs := Vector3(FLAP_SW.x, FLAP_SW.y + 0.012, fz)
	b.flag = M_METAL
	b.box(Transform3D(Basis.IDENTITY, fs + Vector3(0, 0, 0.012)), Vector3(0.004, 0.006, 0.024), ALU)
	b.flag = M_PLASTIC
	b.box(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(8.0)), fs + Vector3(0, 0, 0.026)), Vector3(0.03, 0.009, 0.016), WHITE)
	# Flap position pointer next to the scale.
	b.box(Transform3D(Basis.IDENTITY, Vector3(FLAP_SW.x - 0.003, FLAP_SW.y + 0.032, fz + 0.002)),
		Vector3(0.008, 0.003, 0.003), Color(0.9, 0.5, 0.1))
	# Panel lighting / radio dimmer knobs, ELT switch toggle.
	for x: float in [-0.535, 0.535]:
		knob(Vector3(x, -0.06, fz), Vector3.BACK, 0.006, 0.01, KNOB, 10)
	b.flag = M_METAL
	b.tube(PackedVector3Array([Vector3(0.43, 0.172, fz), Vector3(0.43, 0.178, fz + 0.012)]),
		PackedFloat32Array([0.0018, 0.0015]), PackedFloat32Array([0.0018, 0.0015]), 6, Vector3.RIGHT, true, CHROME)
	b.flag = M_PLASTIC


func _gauges() -> void:
	for g in GAUGES:
		var c := Vector3(float(g[1]), float(g[2]), PANEL_Z + 0.0015)
		var size: float = g[3]
		b.surface(ID.S_GAUGES)
		_rect_gauge(int(g[0]), c, Vector2(size, size), float(g[2]) * 0.1 + float(g[1]))
		# Raised bezel with a sloped inner wall (instrument sits in the panel).
		b.surface(ID.S_INTERIOR)
		b.flag = M_PLASTIC
		var r := size * 0.5
		var prof := PackedVector2Array([Vector2(-0.0015, r), Vector2(0.004, r + 0.0015),
			Vector2(0.0055, r + 0.004), Vector2(0.004, r + 0.0065), Vector2(-0.0005, r + 0.0075)])
		b.revolve(c, Vector3.BACK, Vector3.UP, prof, 20, BLACK)
	b.surface(ID.S_INTERIOR)
	b.flag = M_PLASTIC


func _rect_gauge(id: int, c: Vector3, size: Vector2, variant: float) -> void:
	var f := b.flag
	b.flag = float(id)
	var col := Color(variant, 0.0, 0.0)
	var h := size * 0.5
	var n := Vector3.BACK
	var v0 := b.vertex(c + Vector3(-h.x, h.y, 0.0), n, col, Vector2(0, 0))
	var v1 := b.vertex(c + Vector3(h.x, h.y, 0.0), n, col, Vector2(1, 0))
	var v2 := b.vertex(c + Vector3(h.x, -h.y, 0.0), n, col, Vector2(1, 1))
	var v3 := b.vertex(c + Vector3(-h.x, -h.y, 0.0), n, col, Vector2(0, 1))
	b.quad(v0, v1, v2, v3)
	b.flag = f


# =============================================================================================
# Pedestal: trim wheel, fuel selector
# =============================================================================================

func _pedestal() -> void:
	# Small console from the panel bottom down to the floor between the seats.
	b.flag = M_PLASTIC
	pillow(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-20.0)), Vector3(0.0, -0.43, -1.06)),
		Vector3(0.11, 0.30, 0.10), 0.25, PANEL * 0.85, 12, 7)
	# Elevator trim wheel (vertical, axis X) with ribbed rim.
	var tc := Vector3(0.0, -0.40, -0.995)
	b.flag = M_RUBBER
	var prof := PackedVector2Array()
	for k in 7:
		var t := float(k) / 6.0
		prof.append(Vector2(lerpf(-0.009, 0.009, t), 0.068 - 0.004 * pow(2.0 * t - 1.0, 2.0)))
	b.revolve(tc, Vector3.RIGHT, Vector3.UP, prof, 28, Color(0.07, 0.07, 0.075))
	for k in 14:
		var a := TAU * float(k) / 14.0
		var dirv := Vector3(0.0, cos(a), sin(a))
		b.box(Transform3D(Basis(Vector3.RIGHT, -a), tc + dirv * 0.069), Vector3(0.016, 0.004, 0.006), BLACK)
	decal(tc + Vector3(0.0125, 0.02, -0.03), Vector3(0, 0, 1), Vector3.UP, 0.016, 0.064, ATLAS_TRIM)
	# Fuel selector on the floor: round placard and a black handle.
	var fsel := Vector3(0.0, FLOOR_Y + 0.12, -0.86)
	var flat := Basis(Vector3.RIGHT, deg_to_rad(-60.0))
	b.flag = M_PLASTIC
	pillow(Transform3D(flat, fsel + Vector3(0, -0.01, 0.0)), Vector3(0.12, 0.12, 0.02), 0.3, BLACK, 12, 5)
	decal(fsel + flat * Vector3(0, 0, 0.0115), flat * Vector3.RIGHT, flat * Vector3.UP, 0.10, 0.10, ATLAS_FUEL_SEL)
	pillow(Transform3D(flat * Basis(Vector3.BACK, deg_to_rad(0.0)), fsel + flat * Vector3(0, 0.0, 0.025)),
		Vector3(0.022, 0.085, 0.03), 0.4, Color(0.75, 0.73, 0.68), 10, 5)


# =============================================================================================
# Seats, headset, checklist
# =============================================================================================

func _seat(x: float, z_rear: float, width: float, rear_bench: bool = false) -> void:
	b.flag = M_FABRIC
	var cush := Transform3D(Basis(Vector3.RIGHT, deg_to_rad(7.0)), Vector3(x, -0.40, z_rear - 0.25))
	pillow(cush, Vector3(width, 0.12, 0.50), 0.32, SEAT, 18, 9)
	pillow(cush.translated_local(Vector3(0, 0.05, 0.0)), Vector3(width * 0.62, 0.05, 0.42), 0.35, SEAT_INSERT, 14, 5)
	var bb := Basis(Vector3.RIGHT, deg_to_rad(14.0))
	var base := Vector3(x, -0.36, z_rear)
	pillow(Transform3D(bb, base + bb * Vector3(0.0, 0.32, 0.05)), Vector3(width, 0.66, 0.13), 0.3, SEAT, 18, 11)
	pillow(Transform3D(bb, base + bb * Vector3(0.0, 0.30, -0.012)), Vector3(width * 0.62, 0.52, 0.03), 0.35,
		SEAT_INSERT, 14, 7)
	if not rear_bench:
		pillow(Transform3D(bb, base + bb * Vector3(0.0, 0.73, 0.06)), Vector3(width * 0.6, 0.17, 0.1), 0.35, SEAT, 14, 7)
		# Seat frame, rails and adjustment handle.
		b.flag = M_METAL
		for sx: float in [-0.16, 0.16]:
			b.tube(PackedVector3Array([Vector3(x + sx, FLOOR_Y + 0.02, z_rear - 0.62), Vector3(x + sx, FLOOR_Y + 0.02,
				z_rear + 0.12)]), PackedFloat32Array([0.008, 0.008]), PackedFloat32Array([0.006, 0.006]), 6,
				Vector3.UP, true, ALU)
			b.tube(PackedVector3Array([Vector3(x + sx, FLOOR_Y + 0.02, z_rear - 0.45), Vector3(x + sx, -0.47,
				z_rear - 0.38), Vector3(x + sx, -0.47, z_rear - 0.05), Vector3(x + sx, FLOOR_Y + 0.02, z_rear + 0.02)]),
				PackedFloat32Array([0.009, 0.009, 0.009, 0.009]), PackedFloat32Array([0.009, 0.009, 0.009, 0.009]), 6,
				Vector3.RIGHT, true, Color(0.25, 0.25, 0.27))
		b.tube(PackedVector3Array([Vector3(x - 0.05, -0.49, z_rear - 0.50), Vector3(x - 0.03, -0.50, z_rear - 0.56),
			Vector3(x + 0.05, -0.50, z_rear - 0.56)]), PackedFloat32Array([0.005, 0.005, 0.005]),
			PackedFloat32Array([0.005, 0.005, 0.005]), 6, Vector3.UP, true, CHROME)
		# Lap belt lying on the cushion and its buckle.
		b.flag = M_FABRIC
		var belt := PackedVector3Array()
		for k in 6:
			var t := float(k) / 5.0
			belt.append(Vector3(x + lerpf(-width * 0.55, width * 0.15, t), -0.33 + 0.012 * sin(t * PI),
				z_rear - 0.12 - 0.05 * sin(t * PI)))
		b.tube(belt, PackedFloat32Array([0.022, 0.022, 0.022, 0.022, 0.022, 0.022]),
			PackedFloat32Array([0.002, 0.002, 0.002, 0.002, 0.002, 0.002]), 4, Vector3.UP, true,
			Color(0.16, 0.17, 0.2))
		b.flag = M_METAL
		b.box(Transform3D(Basis(Vector3.UP, 0.4), belt[5] + Vector3(0.02, 0.002, 0.0)), Vector3(0.05, 0.006, 0.03),
			Color(0.35, 0.35, 0.36))
	b.flag = M_PLASTIC


func _seats() -> void:
	_seat(-0.27, -0.41, 0.44)
	_seat(0.27, -0.41, 0.44)
	_seat(0.0, 0.95, 0.96, true)
	# Checklist lying on the right seat cushion.
	var cb := Basis(Vector3.UP, deg_to_rad(-14.0)) * Basis(Vector3.RIGHT, deg_to_rad(-83.0))
	decal(Vector3(0.21, -0.329, -0.62), cb * Vector3.RIGHT, cb * Vector3.UP, 0.15, 0.214, ATLAS_CHECKLIST)


func _headset() -> void:
	# Headset hanging over the right seat's headrest: headband over the top, ear cups on
	# either side of the headrest, mic boom and a coiled cable down the seat back.
	var bb := Basis(Vector3.RIGHT, deg_to_rad(14.0))
	var base := Vector3(0.27, -0.36, -0.41)
	var hr := base + bb * Vector3(0.0, 0.73, 0.06)        # headrest centre
	var up := bb * Vector3.UP
	var fwd := bb * Vector3.FORWARD
	var band := PackedVector3Array()
	var ra := PackedFloat32Array()
	var rb := PackedFloat32Array()
	for k in 9:
		var a := PI * float(k) / 8.0
		band.append(hr + Vector3(0.03, 0.0, 0.0) + up * (sin(a) * 0.10 + 0.01) + fwd * (cos(a) * 0.085))
		ra.append(0.016)
		rb.append(0.006)
	b.flag = M_RUBBER
	b.tube(band, ra, rb, 6, Vector3.RIGHT, true, Color(0.08, 0.08, 0.09))
	for s: float in [-1.0, 1.0]:
		var cup := hr + Vector3(0.03, 0.0, 0.0) + up * 0.0 + fwd * (s * 0.085)
		var axis := fwd * s
		b.flag = M_PLASTIC
		pillow(Transform3D(Basis.looking_at(axis, up), cup + axis * 0.02), Vector3(0.075, 0.095, 0.045), 0.45,
			Color(0.10, 0.10, 0.11), 12, 6)
		b.flag = M_RUBBER
		pillow(Transform3D(Basis.looking_at(axis, up), cup - axis * 0.004), Vector3(0.07, 0.09, 0.02), 0.6,
			Color(0.04, 0.04, 0.045), 12, 5)
		if s > 0.0:
			decal(cup + axis * 0.0435, Basis.looking_at(axis, up) * Vector3.LEFT, up, 0.05, 0.05, ATLAS_HEADSET)
			# Mic boom.
			b.flag = M_METAL
			var m0 := cup + axis * 0.03 + up * -0.02
			b.tube(PackedVector3Array([m0, m0 + Vector3(-0.06, -0.03, 0.0) + axis * 0.02,
				m0 + Vector3(-0.13, -0.02, 0.0) + axis * 0.01]), PackedFloat32Array([0.003, 0.003, 0.003]),
				PackedFloat32Array([0.003, 0.003, 0.003]), 5, Vector3.UP, true, Color(0.12, 0.12, 0.13))
			b.flag = M_FABRIC
			b.ellipsoid(m0 + Vector3(-0.135, -0.02, 0.0) + axis * 0.01, Vector3(0.012, 0.012, 0.012), 8, 5,
				Color(0.05, 0.05, 0.05))
			# Cable down the seat back towards the floor jacks.
			b.flag = M_RUBBER
			var cab := PackedVector3Array()
			var cr := PackedFloat32Array()
			for k in 8:
				var t := float(k) / 7.0
				cab.append(cup - up * 0.04 + Vector3(0.06 * sin(t * 5.0), -0.5 * t, 0.0) + fwd * (0.02 + 0.03 * t))
				cr.append(0.0035)
			b.tube(cab, cr, cr, 5, Vector3.RIGHT, true, Color(0.06, 0.06, 0.065))
	b.flag = M_PLASTIC


# =============================================================================================
# Doors and pillars
# =============================================================================================

func _doors() -> void:
	var zs: PackedFloat32Array = [-0.90, -0.7, -0.45, -0.2, 0.05, 0.25, 0.36]
	for sgn: float in [-1.0, 1.0]:
		# Door card: lower part darker vinyl, upper part beige, following the wall.
		var ys: PackedFloat32Array = [-0.50, -0.38, -0.26, -0.12, 0.0, 0.08, 0.13]
		var rows: Array = []
		var cols: Array = []
		for y in ys:
			var row := PackedVector3Array()
			for z in zs:
				row.append(Vector3(sgn * wall_x(z, y, 0.016), y, z))
			rows.append(row)
			cols.append(VINYL_DARK if y < -0.2 else VINYL)
		b.flag = M_VINYL
		b.grid(rows, false, cols, [], false, sgn < 0.0)
		# Armrest / door pull.
		var ax := sgn * (wall_x(-0.1, -0.06, 0.016) - 0.035)
		pillow(Transform3D(Basis.IDENTITY, Vector3(ax, -0.075, -0.15)), Vector3(0.07, 0.045, 0.46), 0.35,
			VINYL_DARK, 14, 6)
		# Map pocket on the lower door card.
		pillow(Transform3D(Basis.IDENTITY, Vector3(sgn * (wall_x(-0.2, -0.38, 0.016) - 0.012), -0.37, -0.25)),
			Vector3(0.025, 0.13, 0.40), 0.3, VINYL_DARK * 0.8, 12, 5)
		# Inside door handle (chrome lever) with its placard.
		var hz := -0.02
		var hy := 0.045
		var hx := sgn * (wall_x(hz, hy, 0.016) - 0.012)
		b.flag = M_METAL
		b.tube(PackedVector3Array([Vector3(hx, hy, hz + 0.04), Vector3(hx - sgn * 0.012, hy, hz),
			Vector3(hx - sgn * 0.012, hy, hz - 0.09)]), PackedFloat32Array([0.007, 0.007, 0.006]),
			PackedFloat32Array([0.007, 0.007, 0.006]), 8, Vector3.UP, true, CHROME)
		decal(Vector3(sgn * (wall_x(hz + 0.03, hy + 0.04, 0.0175)), hy + 0.04, hz - 0.03), Vector3(0, 0, -sgn),
			Vector3.UP, 0.08, 0.03, ATLAS_DOOR)
		# Window latch at the lower front corner of the door window.
		b.flag = M_PLASTIC
		b.box(Transform3D(Basis.IDENTITY, Vector3(sgn * (wall_x(-0.7, 0.17, 0.022)), 0.17, -0.7)), Vector3(0.014, 0.012, 0.045),
			BLACK)
		# Sill trim along the bottom of the door window.
		b.flag = M_VINYL
		var sill := PackedVector3Array()
		var sr := PackedFloat32Array()
		var sr2 := PackedFloat32Array()
		for k in 7:
			var z := lerpf(-0.93, 0.37, float(k) / 6.0)
			var y := lerpf(0.255, 0.145, smoothstep(-1.12, -0.80, z))
			var ys2 := maxf(y, 0.15)
			sill.append(Vector3(sgn * (wall_x(z, ys2, 0.012)), ys2 - 0.005, z))
			sr.append(0.012)
			sr2.append(0.016)
		b.tube(sill, sr, sr2, 6, Vector3.UP, true, VINYL_DARK)
	b.flag = M_PLASTIC


## Slim trim over the windscreen (A) pillars and the door rear (B) pillars.
func _pillars() -> void:
	b.flag = M_VINYL
	for sgn: float in [-1.0, 1.0]:
		for kp in [[2, 3], [4, 5]]:
			var ka: Array = AF.KEYS[kp[0]]
			var kb: Array = AF.KEYS[kp[1]]
			var path := PackedVector3Array()
			var ra := PackedFloat32Array()
			var rb := PackedFloat32Array()
			for j in range(AF.JS, AF.JR + 2):
				var t := clampf(float(j - AF.JS) / float(AF.JR - AF.JS), 0.0, 1.0)
				var z := (lerpf(ka[0], ka[1], t) + lerpf(kb[0], kb[1], t)) * 0.5
				var sp := af._sec(z)
				var p: Vector3 = af._sec_point(z, sp, af._row_theta(j, z, sp))
				var inward := Vector3(-p.x, (sp[5] - p.y) * 0.6, 0.0).normalized()
				path.append(Vector3(sgn * p.x, p.y, p.z) + Vector3(sgn * inward.x, inward.y, 0.0) * 0.011)
				ra.append(0.019 if kp[0] == 2 else 0.032)
				rb.append(0.010)
			b.tube(path, ra, rb, 8, Vector3(0.0, 0.0, -1.0), true, VINYL_DARK if kp[0] == 2 else VINYL)
	# Windscreen header: trim along the top edge of the windscreen, pillar to pillar.
	var hz := (float(AF.KEYS[2][1]) + float(AF.KEYS[3][1])) * 0.5
	var hsp := af._sec(hz)
	var hpath := PackedVector3Array()
	var hra := PackedFloat32Array()
	for j in range(AF.JR, AF.JT + 1):
		var p2: Vector3 = af._sec_point(hz, hsp, af._row_theta(j, hz, hsp))
		hpath.insert(0, Vector3(p2.x, p2.y, hz) + Vector3(-p2.x, hsp[5] - p2.y, 0.0).normalized() * 0.012)
		if j > AF.JR and j < AF.JT:
			hpath.append(Vector3(-p2.x, p2.y, hz) + Vector3(p2.x, hsp[5] - p2.y, 0.0).normalized() * 0.012)
	var sorted := PackedVector3Array()
	var xs: Array = []
	for p3 in hpath:
		xs.append(p3)
	xs.sort_custom(func(a: Vector3, c: Vector3) -> bool: return a.x < c.x)
	for p3 in xs:
		sorted.append(p3)
		hra.append(0.024)
	b.tube(sorted, hra, PackedFloat32Array(Array(hra).map(func(v: float) -> float: return 0.011)), 8,
		Vector3(0.0, 0.0, -1.0), true, VINYL_DARK)
	b.flag = M_PLASTIC


# =============================================================================================
# Compass, sun visors
# =============================================================================================

func _compass() -> void:
	var c := Vector3(0.0, 0.565, -0.835)
	b.flag = M_PLASTIC
	pillow(Transform3D(Basis.IDENTITY, c), Vector3(0.072, 0.058, 0.07), 0.35, BLACK, 12, 6)
	# Bracket up to the windscreen top / roof.
	b.flag = M_METAL
	b.tube(PackedVector3Array([c + Vector3(0, 0.025, -0.01), c + Vector3(0, 0.12, 0.02), Vector3(0.0, 0.81, -0.53)]),
		PackedFloat32Array([0.006, 0.005, 0.007]), PackedFloat32Array([0.003, 0.003, 0.004]), 6, Vector3.RIGHT, true,
		Color(0.12, 0.12, 0.13))
	# Card window (gauge shader, id 15) and correction card below.
	b.surface(ID.S_GAUGES)
	_rect_gauge(G_COMPASS, c + Vector3(0, 0.002, 0.0355), Vector2(0.052, 0.024), 0.0)
	b.surface(ID.S_INTERIOR)
	decal(c + Vector3(0, -0.042, 0.03), Vector3.RIGHT, Vector3.UP, 0.05, 0.025, ATLAS_COMPASS_CARD)
	b.flag = M_PLASTIC
	b.box(Transform3D(Basis.IDENTITY, c + Vector3(0, -0.042, 0.028)), Vector3(0.054, 0.028, 0.003), BLACK)


func _visors() -> void:
	for sgn: float in [-1.0, 1.0]:
		var hinge := Vector3(sgn * 0.26, 0.795, -0.50)
		# Left visor stowed against the headliner, right one folded half down.
		var ang := deg_to_rad(8.0 if sgn < 0.0 else 62.0)
		var bs := Basis(Vector3.RIGHT, ang) * Basis(Vector3.RIGHT, deg_to_rad(-90.0))
		var xf := Transform3D(bs, hinge + bs * Vector3(0.0, -0.075, -0.012))
		b.flag = M_VINYL
		pillow(xf, Vector3(0.30, 0.15, 0.016), 0.25, Color(0.55, 0.52, 0.47), 12, 5)
		b.flag = M_METAL
		b.tube(PackedVector3Array([hinge + Vector3(-sgn * 0.16, 0.0, 0.0), hinge + Vector3(sgn * 0.15, 0.0, 0.0)]),
			PackedFloat32Array([0.005, 0.005]), PackedFloat32Array([0.005, 0.005]), 6, Vector3.UP, true, ALU)
	b.flag = M_PLASTIC


# =============================================================================================
# Yokes and throttle (skinned)
# =============================================================================================

func _yokes(rest: Array[Transform3D]) -> void:
	for k in 2:
		var x := YOKE_X[k]
		var bone := ID.B_YOKE_L if k == 0 else ID.B_YOKE_R
		var pivot := Vector3(x, YOKE_Y, YOKE_Z)
		rest[bone] = Transform3D(Basis.IDENTITY, pivot)
		# Rubber boot at the panel (fixed).
		b.bone = ID.B_ROOT
		b.flag = M_RUBBER
		var boot := PackedVector2Array([Vector2(0.0, 0.021), Vector2(0.006, 0.019), Vector2(0.012, 0.016),
			Vector2(0.02, 0.0135), Vector2(0.03, 0.012)])
		b.revolve(Vector3(x, YOKE_Y, PANEL_Z - 0.002), Vector3.BACK, Vector3.UP, boot, 12, BLACK)
		# Chrome shaft, hub with emblem, ram's-horn arms with grips.
		b.bone = bone
		b.flag = M_METAL
		b.tube(PackedVector3Array([Vector3(x, YOKE_Y, PANEL_Z - 0.08), Vector3(x, YOKE_Y, YOKE_Z - 0.02)]),
			PackedFloat32Array([0.0105, 0.0105]), PackedFloat32Array([0.0105, 0.0105]), 10, Vector3.UP, true, CHROME)
		b.flag = M_PLASTIC
		pillow(Transform3D(Basis.IDENTITY, pivot + Vector3(0, 0.002, 0.0)), Vector3(0.085, 0.058, 0.045), 0.3,
			Color(0.07, 0.07, 0.075), 14, 7)
		decal(pivot + Vector3(0, 0.004, 0.0232), Vector3.RIGHT, Vector3.UP, 0.062, 0.031, ATLAS_EMBLEM)
		for s: float in [-1.0, 1.0]:
			var pts := [Vector3(0.035, -0.006, 0.0), Vector3(0.075, -0.018, 0.004), Vector3(0.112, -0.016, 0.008),
				Vector3(0.135, 0.004, 0.012), Vector3(0.143, 0.035, 0.016)]
			var arm := PackedVector3Array()
			var ra := PackedFloat32Array()
			var rb := PackedFloat32Array()
			for p in pts:
				arm.append(pivot + Vector3(s * p.x, p.y, p.z))
				ra.append(0.0145)
				rb.append(0.011)
			b.tube(arm, ra, rb, 10, Vector3.UP, true, Color(0.07, 0.07, 0.075))
			# Grip with finger ridges.
			b.flag = M_RUBBER
			var grip := PackedVector3Array()
			var ga := PackedFloat32Array()
			for q in 9:
				var t := float(q) / 8.0
				grip.append(pivot + Vector3(s * (0.143 - 0.006 * t), 0.035 + 0.075 * t, 0.016 + 0.006 * t))
				var ridge := 0.0018 * absf(sin(t * PI * 4.0))
				ga.append(0.0175 + ridge - 0.003 * t)
			b.tube(grip, ga, ga, 10, Vector3.BACK, true, Color(0.045, 0.045, 0.048))
			b.flag = M_PLASTIC
			if k == 0 and s < 0.0:
				# PTT button (red) and electric trim rocker on the pilot's left horn.
				b.ellipsoid(pivot + Vector3(-0.132, 0.10, 0.03), Vector3(0.006, 0.004, 0.006), 8, 4, RED)
				b.box(Transform3D(Basis.IDENTITY, pivot + Vector3(-0.140, 0.115, 0.024)), Vector3(0.008, 0.012, 0.006), BLACK)
	b.bone = ID.B_ROOT
	b.flag = M_PLASTIC


func _throttle(rest: Array[Transform3D]) -> void:
	var base := Vector3(THROTTLE.x, THROTTLE.y, PANEL_Z)
	rest[ID.B_THROTTLE] = Transform3D(Basis.IDENTITY, base)
	b.bone = ID.B_THROTTLE
	b.flag = M_METAL
	b.tube(PackedVector3Array([base + Vector3(0, 0, -0.01), base + Vector3(0, 0, 0.07)]),
		PackedFloat32Array([0.0055, 0.0055]), PackedFloat32Array([0.0055, 0.0055]), 8, Vector3.UP, false, CHROME)
	b.flag = M_RUBBER
	var prof := PackedVector2Array()
	for k in 9:
		var t := float(k) / 8.0
		prof.append(Vector2(0.066 + t * 0.03, 0.017 + 0.003 * sin(t * PI) + 0.0012 * float(k % 2)))
	prof.append(Vector2(0.097, 0.012))
	b.revolve(base, Vector3.BACK, Vector3.UP, prof, 14, Color(0.05, 0.05, 0.055))
	b.fan(_ring(base + Vector3(0, 0, 0.097), 0.012, 14), base + Vector3(0, 0, 0.099), Vector3.BACK,
		Color(0.05, 0.05, 0.055))
	b.bone = ID.B_ROOT
	# Mixture (red, ribbed) and the throttle friction lock, fixed.
	var mp := Vector3(MIXTURE.x, MIXTURE.y, PANEL_Z)
	b.flag = M_METAL
	b.tube(PackedVector3Array([mp + Vector3(0, 0, -0.01), mp + Vector3(0, 0, 0.03)]), PackedFloat32Array([0.0045, 0.0045]),
		PackedFloat32Array([0.0045, 0.0045]), 8, Vector3.UP, false, CHROME)
	b.flag = M_PLASTIC
	var mprof := PackedVector2Array()
	for k in 9:
		var t := float(k) / 8.0
		mprof.append(Vector2(0.03 + t * 0.022, 0.0145 + 0.0013 * float(k % 2)))
	mprof.append(Vector2(0.053, 0.009))
	b.revolve(mp, Vector3.BACK, Vector3.UP, mprof, 14, Color(0.62, 0.06, 0.04))
	b.fan(_ring(mp + Vector3(0, 0, 0.053), 0.009, 14), mp + Vector3(0, 0, 0.054), Vector3.BACK, Color(0.62, 0.06, 0.04))
	b.flag = M_METAL
	knob(Vector3(THROTTLE.x + 0.035, THROTTLE.y - 0.012, PANEL_Z), Vector3.BACK, 0.006, 0.012, ALU, 8)
	b.flag = M_PLASTIC


func _ring(c: Vector3, r: float, n: int) -> PackedVector3Array:
	var out := PackedVector3Array()
	for k in n:
		var a := TAU * float(k) / float(n)
		out.append(c + Vector3(cos(a) * r, sin(a) * r, 0.0))
	return out
