extends RefCounted
## Exterior geometry of the procedural high-wing trainer (C172-like proportions).
## Body axes: +X right, +Y up, -Z forward, metres, origin = centre of gravity.
## Ground contact (must match the flight model): nose wheel bottom (0, -1.2, -1.6),
## main wheel bottoms (+-1.25, -1.2, 0.35).

const ID := preload("res://scripts/aircraft/model_ids.gd")
const MB := preload("res://scripts/aircraft/model_mesh_builder.gd")

const WHITE := Color(0.80, 0.80, 0.79)
const BLUE := Color(0.05, 0.15, 0.40)
const DARK := Color(0.05, 0.05, 0.055)
const RUBBER := Color(0.07, 0.07, 0.075, 0.0)     # alpha 0 = rubber finish (aircraft_metal)
const BLACK_PAINT := Color(0.05, 0.05, 0.055, 0.5)
const HUB := Color(0.62, 0.63, 0.65)
const CHROME := Color(0.85, 0.86, 0.88)
const ALU := Color(0.70, 0.71, 0.73)

# Wing
const WING_UH := 0.73            # hinge chord fraction of flaps/ailerons
const CS_GAP := 0.012            # chord fraction gap between wing and control surface
const WING_TE_Z := 1.18
const WING_ROOT_LE := -0.45
const WING_TIP_LE := 0.04
const WING_KINK := 2.6
const WING_TIP := 5.5
const DIHEDRAL := 1.7
# Tail
const STAB_Y := 0.12
const STAB_HINGE := 5.02
const FIN_HINGE_0 := 5.136       # rudder hinge z at y = 0.04
const FIN_HINGE_SLOPE := 0.13

# --- Fuselage stations ----------------------------------------------------------------------
const FZ: PackedFloat32Array = [-2.25, -2.15, -1.95, -1.65, -1.35, -1.20, -0.95, -0.75, -0.55, 0.00,
	0.80, 1.20, 1.60, 2.10, 2.80, 3.60, 4.40, 4.90, 5.20, 5.28]
const FBOT: PackedFloat32Array = [-0.36, -0.44, -0.52, -0.58, -0.62, -0.64, -0.66, -0.67, -0.67, -0.67,
	-0.65, -0.61, -0.54, -0.45, -0.32, -0.18, -0.05, 0.03, 0.09, 0.15]
const FTOP: PackedFloat32Array = [0.17, 0.22, 0.26, 0.29, 0.30, 0.31, 0.50, 0.68, 0.83, 0.85,
	0.85, 0.84, 0.78, 0.68, 0.57, 0.48, 0.40, 0.36, 0.33, 0.28]
const FHW: PackedFloat32Array = [0.33, 0.42, 0.48, 0.51, 0.53, 0.545, 0.555, 0.56, 0.56, 0.56,
	0.555, 0.53, 0.47, 0.40, 0.32, 0.23, 0.155, 0.105, 0.065, 0.02]
const FNBOT: PackedFloat32Array = [2.2, 2.3, 2.5, 2.7, 2.9, 3.0, 3.1, 3.2, 3.2, 3.2,
	3.2, 3.1, 3.0, 2.8, 2.6, 2.4, 2.3, 2.2, 2.2, 2.2]
const FNTOP: PackedFloat32Array = [2.2, 2.3, 2.6, 3.0, 3.6, 4.0, 3.8, 3.3, 3.0, 2.8,
	2.8, 2.7, 2.6, 2.4, 2.3, 2.2, 2.2, 2.2, 2.2, 2.2]
const FMID: PackedFloat32Array = [0.45, 0.45, 0.45, 0.44, 0.43, 0.42, 0.42, 0.42, 0.42, 0.42,
	0.42, 0.43, 0.45, 0.47, 0.48, 0.5, 0.5, 0.5, 0.5, 0.5]
const FTUMB: PackedFloat32Array = [0.02, 0.03, 0.05, 0.06, 0.08, 0.09, 0.10, 0.10, 0.10, 0.10,
	0.10, 0.10, 0.08, 0.06, 0.04, 0.02, 0.0, 0.0, 0.0, 0.0]

const SILL_Y := 0.30           # window sill at the windscreen
const SILL_Y_CABIN := 0.15     # door / rear window sill
const ROOF_Y := 0.79
const JS := 11   # half-ring row of the window sill
const JR := 17   # half-ring row of the window top (roof edge)
const JT := 23   # top centre row
# Key lines along the fuselage: [z at/below sill, z at/above roof edge]; stations in between.
const KEYS: Array = [[-2.25, -2.25], [-1.20, -1.20], [-0.975, -0.485], [-0.945, -0.455], [0.38, 0.38],
	[0.46, 0.46], [1.42, 1.18], [1.48, 1.24], [2.00, 2.00], [5.28, 5.28]]
const KEY_COUNTS: PackedInt32Array = [12, 6, 1, 14, 1, 10, 1, 7, 30]


## Monotone cubic interpolation of a tabulated profile.
class Profile:
	var z: PackedFloat32Array
	var v: PackedFloat32Array
	var m: PackedFloat32Array

	func _init(zs: PackedFloat32Array, vs: PackedFloat32Array) -> void:
		z = zs
		v = vs
		var n := z.size()
		var d := PackedFloat32Array()
		for k in n - 1:
			d.append((v[k + 1] - v[k]) / (z[k + 1] - z[k]))
		m.resize(n)
		m[0] = d[0]
		m[n - 1] = d[n - 2]
		for k in range(1, n - 1):
			m[k] = 0.0 if d[k - 1] * d[k] <= 0.0 else (d[k - 1] + d[k]) * 0.5
		for k in n - 1:
			if absf(d[k]) < 1e-9:
				m[k] = 0.0
				m[k + 1] = 0.0
				continue
			var a := m[k] / d[k]
			var b := m[k + 1] / d[k]
			var s := a * a + b * b
			if s > 9.0:
				var t := 3.0 / sqrt(s)
				m[k] = t * a * d[k]
				m[k + 1] = t * b * d[k]

	func at(x: float) -> float:
		var n := z.size()
		if x <= z[0]:
			return v[0]
		if x >= z[n - 1]:
			return v[n - 1]
		var k := 0
		while k < n - 2 and x > z[k + 1]:
			k += 1
		var h := z[k + 1] - z[k]
		var t := (x - z[k]) / h
		var t2 := t * t
		var t3 := t2 * t
		return (2.0 * t3 - 3.0 * t2 + 1.0) * v[k] + (t3 - 2.0 * t2 + t) * h * m[k] \
			+ (-2.0 * t3 + 3.0 * t2) * v[k + 1] + (t3 - t2) * h * m[k + 1]


var b: MB
var rest: Array[Transform3D] = []
var _pbot: Profile
var _ptop: Profile
var _phw: Profile
var _pnb: Profile
var _pnt: Profile
var _pmid: Profile
var _ptum: Profile


func build(builder: MB, rest_out: Array[Transform3D]) -> void:
	b = builder
	b.color = WHITE
	rest = rest_out
	_pbot = Profile.new(FZ, FBOT)
	_ptop = Profile.new(FZ, FTOP)
	_phw = Profile.new(FZ, FHW)
	_pnb = Profile.new(FZ, FNBOT)
	_pnt = Profile.new(FZ, FNTOP)
	_pmid = Profile.new(FZ, FMID)
	_ptum = Profile.new(FZ, FTUMB)
	_fuselage()
	_wings()
	_struts()
	_tail()
	_gear()
	_prop()
	_details()
	_lights()


# =============================================================================================
# Fuselage
# =============================================================================================

## Section parameters at z: [bottom, top, half width, n_bottom, n_top, mid y, tumblehome].
func _sec(z: float) -> PackedFloat32Array:
	var yb := _pbot.at(z)
	var yt := _ptop.at(z)
	var ym := lerpf(yb, yt, _pmid.at(z))
	return PackedFloat32Array([yb, yt, _phw.at(z), _pnb.at(z), _pnt.at(z), ym, _ptum.at(z)])


## Point on the right half of the section at angle th (-90 deg bottom .. +90 deg top).
func _sec_point(z: float, sp: PackedFloat32Array, th: float) -> Vector3:
	var c := maxf(cos(th), 0.0)
	var s := sin(th)
	var n := sp[4] if s > 0.0 else sp[3]
	var e := 2.0 / n
	var x := sp[2] * pow(c, e)
	var y: float
	if s >= 0.0:
		y = sp[5] + (sp[1] - sp[5]) * pow(s, e)
		x *= 1.0 - sp[6] * s * s
	else:
		y = sp[5] - (sp[5] - sp[0]) * pow(-s, e)
	return Vector3(x, y, z)


## Angle on the upper half where the section reaches height y.
func _theta_for_y(sp: PackedFloat32Array, y: float) -> float:
	var ht := sp[1] - sp[5]
	var f := clampf((y - sp[5]) / ht, 0.0, 0.9995)
	return asin(pow(f, sp[4] * 0.5))


func _cabin_weight(z: float) -> float:
	if z < -1.25:
		return smoothstep(-1.55, -1.25, z)
	if z > 2.0:
		return 1.0 - smoothstep(2.0, 2.4, z)
	return 1.0


func _row_t(j: int) -> float:
	if j <= JS:
		return 0.0
	if j >= JR:
		return 1.0
	return float(j - JS) / float(JR - JS)


func _row_theta(j: int, z: float, sp: PackedFloat32Array) -> float:
	var w := _cabin_weight(z)
	var sill := lerpf(SILL_Y, SILL_Y_CABIN, smoothstep(-1.12, -0.80, z))
	var ts := lerpf(deg_to_rad(20.0), _theta_for_y(sp, sill), w)
	var tr := lerpf(deg_to_rad(60.0), _theta_for_y(sp, minf(ROOF_Y, sp[1] - 0.05)), w)
	ts = minf(ts, deg_to_rad(84.0))
	tr = clampf(tr, ts + deg_to_rad(3.0), deg_to_rad(88.0))
	if j <= JS:
		return lerpf(-PI * 0.5, ts, float(j) / float(JS))
	if j <= JR:
		return lerpf(ts, tr, float(j - JS) / float(JR - JS))
	return lerpf(tr, PI * 0.5, float(j - JR) / float(JT - JR))


func _fuselage() -> void:
	# Station list: key-line index + fraction.
	var st_k: PackedInt32Array = []
	var st_f: PackedFloat32Array = []
	var key_station: PackedInt32Array = []
	for k in KEY_COUNTS.size():
		key_station.append(st_k.size())
		for q in KEY_COUNTS[k]:
			st_k.append(k)
			st_f.append(float(q) / float(KEY_COUNTS[k]))
	key_station.append(st_k.size())
	st_k.append(KEY_COUNTS.size() - 1)
	st_f.append(1.0)
	var ns := st_k.size()
	var half := JT + 1
	var ring_n := half * 2 - 2
	var rows: Array = []
	for i in ns:
		var ring := PackedVector3Array()
		ring.resize(ring_n)
		var k := st_k[i]
		for j in half:
			var t := _row_t(j)
			var ka: Array = KEYS[k]
			var kb: Array = KEYS[mini(k + 1, KEYS.size() - 1)]
			var za := lerpf(ka[0], ka[1], t)
			var zb := lerpf(kb[0], kb[1], t)
			var z := lerpf(za, zb, st_f[i])
			var sp := _sec(z)
			var p := _sec_point(z, sp, _row_theta(j, z, sp))
			ring[j] = p
			if j > 0 and j < JT:
				ring[ring_n - j] = Vector3(-p.x, p.y, p.z)
		rows.append(ring)
	# Smooth normals over the whole closed shell.
	var nrm: Array[PackedVector3Array] = []
	for i in ns:
		var z0 := PackedVector3Array()
		z0.resize(ring_n)
		nrm.append(z0)
	for i in ns - 1:
		var r0: PackedVector3Array = rows[i]
		var r1: PackedVector3Array = rows[i + 1]
		for j in ring_n:
			var j1 := (j + 1) % ring_n
			var fn := (r1[j1] - r0[j]).cross(r0[j1] - r1[j])
			nrm[i][j] += fn
			nrm[i][j1] += fn
			nrm[i + 1][j] += fn
			nrm[i + 1][j1] += fn
	# Orientation: outward = away from the local section centre line.
	var probe_i := ns / 2
	var sgn := 1.0 if nrm[probe_i][0].y < 0.0 else -1.0   # bottom-centre normal must point down
	for i in ns:
		for j in ring_n:
			nrm[i][j] = (nrm[i][j] * sgn).normalized()
	# Emit faces into paint or glass surfaces.
	var ks := key_station
	var vidx := {}
	b.bone = ID.B_ROOT
	b.flag = ID.L_FUSELAGE
	for i in ns - 1:
		for r in ring_n:
			var r1 := (r + 1) % ring_n
			var jlo: int
			if r < JT:
				jlo = r
			elif r < ring_n - 1:
				jlo = ring_n - 1 - r
			else:
				jlo = 0
			var glass := false
			if i >= ks[1] and i < ks[2] and jlo >= JS:
				glass = true                               # windscreen
			elif i >= ks[3] and i < ks[4] and jlo >= JS and jlo < JR:
				glass = true                               # door windows
			elif i >= ks[5] and i < ks[6] and jlo >= JS and jlo < JR:
				glass = true                               # rear side windows
			elif i >= ks[7] and i < ks[8] and jlo >= JR - 2:
				glass = true                               # rear "omni" window
			var s := ID.S_GLASS if glass else ID.S_PAINT
			b.surface(s)
			var ids := PackedInt32Array()
			for key in [[i, r], [i + 1, r], [i + 1, r1], [i, r1]]:
				var kk: int = s * 1000000 + int(key[0]) * 1000 + int(key[1])
				if not vidx.has(kk):
					var row: PackedVector3Array = rows[key[0]]
					vidx[kk] = b.vertex(row[key[1]], nrm[key[0]][key[1]], WHITE)
				ids.append(vidx[kk])
			b.quad(ids[0], ids[1], ids[2], ids[3])
	b.surface(ID.S_PAINT)
	# Cowling front face with the two cooling-air inlets, recessed towards the spinner.
	var front: PackedVector3Array = rows[0]
	var c0 := Vector3(0.0, -0.03, -2.21)
	var crow: Array = []
	var ccol: Array = []
	for q in 5:
		var f := float(q) / 5.0
		var ring := PackedVector3Array()
		var cols := PackedColorArray()
		for p in front:
			var pp := p.lerp(c0, f)
			pp.z = lerpf(p.z, -2.20, sqrt(f))
			ring.append(pp)
			var dl := Vector2((absf(pp.x) - 0.215) / 0.085, (pp.y + 0.02) / 0.075)
			cols.append(DARK if dl.length() < 1.0 else WHITE)
		crow.append(ring)
		ccol.append(cols)
	b.grid(crow, true, ccol, [], false, false)
	b.fan(crow[4], c0, Vector3.FORWARD, WHITE)
	# Tail cone end cap.
	var tail_ring: PackedVector3Array = rows[ns - 1]
	var tc := Vector3.ZERO
	for p in tail_ring:
		tc += p
	b.fan(tail_ring, tc / float(tail_ring.size()), Vector3.BACK, WHITE)
	b.flag = ID.L_NONE


## Fuselage surface point at (z, y) on the side `sgn` (used to attach parts).
func fuselage_side_x(z: float, y: float) -> float:
	var sp := _sec(z)
	if y >= sp[5]:
		return _sec_point(z, sp, _theta_for_y(sp, y)).x
	var f := clampf((sp[5] - y) / (sp[5] - sp[0]), 0.0, 0.9995)
	return _sec_point(z, sp, -asin(pow(f, sp[3] * 0.5))).x


# =============================================================================================
# Airfoils / lifting surfaces
# =============================================================================================

static func naca_t(u: float, t: float) -> float:
	var x := clampf(u, 0.0, 1.0)
	return 5.0 * t * (0.2969 * sqrt(x) - 0.1260 * x - 0.3516 * x * x + 0.2843 * x * x * x
		- 0.1036 * x * x * x * x)


static func naca_camber(u: float) -> float:
	const M := 0.02
	const P := 0.4
	if u < P:
		return M / (P * P) * (2.0 * P * u - u * u)
	return M / ((1.0 - P) * (1.0 - P)) * ((1.0 - 2.0 * P) + 2.0 * P * u - u * u)


## Half thickness in metres at chord fraction u. Sections with "aero_off" (fin with dorsal
## fillet) take the thickness of a virtual airfoil starting aero_off metres behind the LE and
## keep a slim constant-width fillet ahead of it.
static func half_thick(sec: Dictionary, u: float) -> float:
	var ch: float = sec["chord"]
	if not sec.has("aero_off"):
		return naca_t(u, sec["t"]) * ch
	var ao: float = sec["aero_off"]
	var ca := ch - ao
	var za := u * ch - ao
	var h := naca_t(za / ca, sec["t"]) * ca if za > 0.0 else 0.0
	var hd := 0.022 * sqrt(clampf(u * ch / 0.25, 0.0, 1.0)) * (1.0 - smoothstep(0.8, 1.0, u))
	return maxf(h, hd)


## Section dictionary: le, cd (chord dir), td (thickness dir), chord, t, cam, u0, u1.
static func foil_pt(sec: Dictionary, u: float, side: float) -> Vector3:
	var ch: float = sec["chord"]
	var off: float = float(sec["cam"]) * naca_camber(u) * ch + side * half_thick(sec, u)
	return (sec["le"] as Vector3) + (sec["cd"] as Vector3) * (u * ch) + (sec["td"] as Vector3) * off


## Closed-at-TE loop for one section. Front panels (u0 == 0) run lower TE -> LE -> upper TE;
## control surfaces (nose = true) get a round nose centred on the hinge at u0.
static func foil_loop(sec: Dictionary, n: int, nose: bool) -> PackedVector3Array:
	var out := PackedVector3Array()
	var u0: float = sec["u0"]
	var u1: float = sec["u1"]
	if not nose:
		if u0 <= 0.0:
			for k in n:
				var tt := -1.0 + 2.0 * float(k) / float(n - 1)
				out.append(foil_pt(sec, u1 * tt * tt, signf(tt)))
		else:
			for k in n:
				out.append(foil_pt(sec, lerpf(u1, u0, float(k) / float(n - 1)), 1.0))
		return out
	var ns := n
	for k in ns:
		out.append(foil_pt(sec, lerpf(u1, u0, float(k) / float(ns - 1)), 1.0))
	var ctr := foil_pt(sec, u0, 0.0)
	var rt := half_thick(sec, u0)
	for k in range(1, 6):
		var ph := PI * 0.5 - PI * float(k) / 6.0
		out.append(ctr - (sec["cd"] as Vector3) * (rt * cos(ph)) + (sec["td"] as Vector3) * (rt * sin(ph)))
	for k in ns:
		out.append(foil_pt(sec, lerpf(u0, u1, float(k) / float(ns - 1)), -1.0))
	return out


## Lofts a lifting-surface panel through `secs`. Adds rear closure (u1 < 1) and end caps.
func foil_panel(secs: Array, n: int, nose: bool, cap0: bool, cap1: bool, col: Color = WHITE) -> void:
	var rows: Array = []
	var cols: Array = []
	for s in secs:
		rows.append(foil_loop(s, n, nose))
		cols.append(col)
	b.grid(rows, false, cols)
	var u1: float = (secs[0] as Dictionary)["u1"]
	if u1 < 0.999:
		var cr: Array = []
		var cn: Array = []
		var cc: Array = []
		for s in secs:
			var lo := foil_pt(s, s["u1"], -1.0)
			var hi := foil_pt(s, s["u1"], 1.0)
			cr.append(PackedVector3Array([lo, hi]))
			var nn: Vector3 = s["cd"]
			cn.append(PackedVector3Array([nn, nn]))
			cc.append(col)
		b.grid(cr, false, cc, cn)
	var first: PackedVector3Array = rows[0]
	var last: PackedVector3Array = rows[rows.size() - 1]
	var span := (_centroid(last) - _centroid(first)).normalized()
	if cap0:
		b.fan(first, _centroid(first), -span, col)
	if cap1:
		b.fan(last, _centroid(last), span, col)


static func _centroid(pts: PackedVector3Array) -> Vector3:
	var c := Vector3.ZERO
	for p in pts:
		c += p
	return c / float(maxi(pts.size(), 1))


## Hinge bone frame through the nose centres of the first and last section.
func hinge_frame(secs: Array, up_ref: Vector3) -> Transform3D:
	var s0: Dictionary = secs[0]
	var s1: Dictionary = secs[secs.size() - 1]
	var p0 := foil_pt(s0, s0["u0"], 0.0)
	var p1 := foil_pt(s1, s1["u0"], 0.0)
	var x := (p1 - p0).normalized()
	if x.x < 0.0:
		x = -x
	var y := (up_ref - x * up_ref.dot(x)).normalized()
	var z := x.cross(y)
	return Transform3D(Basis(x, y, z), (p0 + p1) * 0.5)


# =============================================================================================
# Wings
# =============================================================================================

func wing_sec(s: float, sgn: float, u0: float, u1: float) -> Dictionary:
	var le := WING_ROOT_LE
	var tw := 1.5
	if s > WING_KINK:
		var f := (s - WING_KINK) / (WING_TIP - 0.1 - WING_KINK)
		le = lerpf(WING_ROOT_LE, WING_TIP_LE, f)
		tw = lerpf(1.5, -1.5, f)
	var te := WING_TE_Z
	var t := 0.12
	var droop := 0.0
	if s > 5.33:
		var f2 := clampf((s - 5.33) / 0.17, 0.0, 0.985)
		var r := 1.0 - sqrt(1.0 - f2 * f2)
		le += 0.22 * r
		te -= 0.10 * r
		t *= maxf(sqrt(1.0 - f2 * f2), 0.12)
		droop = 0.035 * f2 * f2
	var chord := te - le
	var twr := deg_to_rad(tw)
	var dih := deg_to_rad(DIHEDRAL) if s > 0.55 else 0.0
	var y0 := 0.935 + maxf(s - 0.55, 0.0) * tan(deg_to_rad(DIHEDRAL)) - droop
	var cd := Vector3(0.0, -sin(twr), cos(twr))
	var td := Vector3(-sgn * sin(dih) * cos(twr), cos(dih) * cos(twr), sin(twr)).normalized()
	td = (td - cd * td.dot(cd)).normalized()
	var pivot := Vector3(sgn * s, y0, le + 0.25 * chord)
	return {"le": pivot - cd * (0.25 * chord), "cd": cd, "td": td, "chord": chord, "t": t, "cam": 1.0,
		"u0": u0, "u1": u1}


func _wing_secs(list: PackedFloat32Array, sgn: float, u0: float, u1: float) -> Array:
	var out: Array = []
	for s in list:
		out.append(wing_sec(s, sgn, u0, u1))
	return out


func _wings() -> void:
	var front_s: PackedFloat32Array = [0.0, 0.28, 0.56, 0.9, 1.25, 1.6, 1.95, 2.3, 2.52, 2.6, 2.67, 2.95,
		3.3, 3.65, 4.0, 4.35, 4.65, 4.91, 5.12, 5.33, 5.40, 5.45, 5.48, 5.497]
	var flap_s: PackedFloat32Array = [0.57, 1.0, 1.5, 2.0, 2.51]
	var ail_s: PackedFloat32Array = [2.68, 3.1, 3.6, 4.1, 4.5, 4.90]
	var ucs := WING_UH + CS_GAP
	b.flag = ID.L_WING
	for sgn: float in [-1.0, 1.0]:
		b.bone = ID.B_ROOT
		b.surface(ID.S_PAINT)
		foil_panel(_wing_secs(front_s, sgn, 0.0, WING_UH), 27, false, false, true)
		# Fixed trailing-edge pieces between/after the control surfaces.
		for rng in [[0.0, 0.28, 0.56], [2.52, 2.6, 2.67], [4.91, 5.12, 5.33, 5.40, 5.45, 5.48, 5.497]]:
			var sl := PackedFloat32Array(rng)
			var secs := _wing_secs(sl, sgn, WING_UH, 1.0)
			_rear_fixed(secs, sl[0] > 0.0, true)
		# Flap (Fowler-like: rotates and slides aft) and aileron.
		var fl := _wing_secs(flap_s, sgn, ucs, 1.0)
		var fb := ID.B_FLAP_L if sgn < 0.0 else ID.B_FLAP_R
		rest[fb] = hinge_frame(fl, Vector3.UP)
		b.bone = fb
		foil_panel(fl, 7, true, true, true)
		var al := _wing_secs(ail_s, sgn, ucs, 1.0)
		var ab := ID.B_AILERON_L if sgn < 0.0 else ID.B_AILERON_R
		rest[ab] = hinge_frame(al, Vector3.UP)
		b.bone = ab
		foil_panel(al, 7, true, true, true)
	b.bone = ID.B_ROOT
	b.flag = ID.L_NONE


## Upper and lower skins aft of the hinge line for fixed spans (no nose, no front face).
func _rear_fixed(secs: Array, cap0: bool, cap1: bool) -> void:
	var up: Array = []
	var lo: Array = []
	for s in secs:
		var a := PackedVector3Array()
		var c := PackedVector3Array()
		for k in 7:
			var u := lerpf(s["u0"], 1.0, float(k) / 6.0)
			a.append(foil_pt(s, u, 1.0))
			c.append(foil_pt(s, u, -1.0))
		up.append(a)
		lo.append(c)
	b.grid(up, false, [], [], false, _flip_for(up, secs, 1.0))
	b.grid(lo, false, [], [], false, _flip_for(lo, secs, -1.0))
	for e in [0, secs.size() - 1]:
		if (e == 0 and not cap0) or (e != 0 and not cap1):
			continue
		var ring := PackedVector3Array()
		var su: PackedVector3Array = up[e]
		var sl: PackedVector3Array = lo[e]
		for k in 7:
			ring.append(su[k])
		for k in range(6, -1, -1):
			ring.append(sl[k])
		var other := 1 if e == 0 else secs.size() - 2
		var dir := (_centroid(ring) - _centroid(up[other])).normalized()
		b.fan(ring, _centroid(ring), dir)


## Decide grid flip so the accumulated normals of an open skin point to `side` (+1 up).
func _flip_for(rows: Array, secs: Array, side: float) -> bool:
	var r0: PackedVector3Array = rows[0]
	var r1: PackedVector3Array = rows[1]
	var fn := (r1[0] - r0[0]).cross(r0[1] - r0[0])
	var td: Vector3 = (secs[0] as Dictionary)["td"]
	return fn.dot(td) * side < 0.0


# =============================================================================================
# Struts
# =============================================================================================

func _struts() -> void:
	b.surface(ID.S_PAINT)
	b.bone = ID.B_ROOT
	for sgn: float in [-1.0, 1.0]:
		var ws := wing_sec(2.95, sgn, 0.0, 1.0)
		var top := foil_pt(ws, 0.27, -1.0) + Vector3(0.0, 0.01, 0.0)
		var bot := Vector3(sgn * (fuselage_side_x(0.10, -0.50) - 0.02), -0.50, 0.10)
		var path := PackedVector3Array()
		var ra := PackedFloat32Array()
		var rb := PackedFloat32Array()
		for k in 9:
			var f := float(k) / 8.0
			path.append(bot.lerp(top, f))
			var w := 1.0 if (f > 0.04 and f < 0.96) else 0.75
			ra.append(0.055 * w)
			rb.append(0.018 * w)
		b.tube(path, ra, rb, 10, Vector3.BACK, true, WHITE)
		# Small fairings at both ends.
		b.ellipsoid(bot + Vector3(sgn * 0.02, 0.0, 0.0), Vector3(0.05, 0.04, 0.09), 8, 5, WHITE)
		b.ellipsoid(top + Vector3(0.0, -0.015, 0.0), Vector3(0.06, 0.03, 0.10), 8, 5, WHITE)


# =============================================================================================
# Empennage
# =============================================================================================

func _stab_le(s: float) -> float:
	return 4.45 + 0.17 * (s / 1.45)


func _stab_te(s: float) -> float:
	return 5.58 - 0.10 * (s / 1.45)


func _stab_sec(s: float, sgn: float, le: float, te: float, u0_abs: float, u1_abs: float,
		tscale: float = 1.0) -> Dictionary:
	var ch := te - le
	return {"le": Vector3(sgn * s, STAB_Y, le), "cd": Vector3.BACK, "td": Vector3.UP, "chord": ch,
		"t": 0.09 * tscale, "cam": 0.0, "u0": clampf((u0_abs - le) / ch, 0.0, 1.0),
		"u1": clampf((u1_abs - le) / ch, 0.0, 1.0)}


func _fin_le(y: float) -> float:
	var ys: PackedFloat32Array = [0.28, 0.50, 0.58, 0.64, 0.72, 0.85, 1.05, 1.25, 1.40]
	var zs: PackedFloat32Array = [2.45, 2.62, 2.85, 3.50, 4.00, 4.30, 4.51, 4.72, 4.88]
	if y <= ys[0]:
		return zs[0]
	for k in ys.size() - 1:
		if y <= ys[k + 1]:
			return lerpf(zs[k], zs[k + 1], (y - ys[k]) / (ys[k + 1] - ys[k]))
	return zs[zs.size() - 1]


func _fin_te(y: float) -> float:
	return 5.66 - 0.04 * (y - 0.04) / 1.38


func _fin_hinge(y: float) -> float:
	return FIN_HINGE_0 + (y - 0.04) * FIN_HINGE_SLOPE


## Leading edge of the "aerodynamic" fin (straight swept line, extended down into the fuselage).
func _fin_aero_le(y: float) -> float:
	return 4.30 + (y - 0.85) * 1.0545


func _fin_sec(y: float, le: float, te: float, u0_abs: float, u1_abs: float, tscale: float = 1.0) -> Dictionary:
	var ch := te - le
	var sec := {"le": Vector3(0.0, y, le), "cd": Vector3.BACK, "td": Vector3.RIGHT, "chord": ch,
		"t": 0.09 * tscale, "cam": 0.0, "u0": clampf((u0_abs - le) / ch, 0.0, 1.0),
		"u1": clampf((u1_abs - le) / ch, 0.0, 1.0)}
	var ao := _fin_aero_le(y) - le
	if ao > 0.01:
		sec["aero_off"] = minf(ao, ch * 0.7)
	return sec


func _tail() -> void:
	b.surface(ID.S_PAINT)
	var gap := 0.012
	b.flag = ID.L_STAB
	for sgn: float in [-1.0, 1.0]:
		# Fixed stabilizer (front of the hinge line).
		b.bone = ID.B_ROOT
		var st: Array = []
		for s: float in [0.0, 0.3, 0.7, 1.1, 1.45]:
			st.append(_stab_sec(s, sgn, _stab_le(s), _stab_te(s), 0.0, STAB_HINGE))
		foil_panel(st, 21, false, false, true)
		# Elevator with root cut-out (rudder clearance) and horn-balanced tip.
		b.bone = ID.B_ELEVATOR
		var el: Array = []
		for s: float in [0.08, 0.18, 0.28, 0.7, 1.1, 1.44]:
			var te := _stab_te(s)
			if s < 0.28:
				te = lerpf(STAB_HINGE + 0.16, te, (s - 0.08) / 0.20)
			el.append(_stab_sec(s, sgn, _stab_le(s), te, STAB_HINGE + gap, te))
		foil_panel(el, 7, true, true, true)
		var horn: Array = []
		for s: float in [1.46, 1.55, 1.63, 1.69, 1.715, 1.725]:
			var f := clampf((s - 1.46) / 0.265, 0.0, 0.985)
			var r := 1.0 - sqrt(1.0 - f * f)
			var le := _stab_le(1.45) + 0.30 * r
			var te2 := _stab_te(1.45) - 0.22 * r
			var sec := _stab_sec(s, sgn, le, te2, le, te2, maxf(sqrt(1.0 - f * f), 0.2))
			sec["u0"] = 0.0
			sec["u1"] = 1.0
			horn.append(sec)
		foil_panel(horn, 21, false, true, true)
	rest[ID.B_ELEVATOR] = Transform3D(Basis.IDENTITY, Vector3(0.0, STAB_Y, STAB_HINGE + gap))
	# Fixed fin with dorsal fillet.
	b.bone = ID.B_ROOT
	b.flag = ID.L_FIN
	var fin: Array = []
	for y: float in [0.28, 0.50, 0.58, 0.64, 0.72, 0.85, 1.05, 1.25, 1.40]:
		fin.append(_fin_sec(y, _fin_le(y), _fin_te(y), 0.0, _fin_hinge(y)))
	foil_panel(fin, 25, false, false, false)
	# Fin tip fairing covering the top of the rudder.
	var cap: Array = []
	var cap_y: PackedFloat32Array = [1.40, 1.44, 1.47, 1.49]
	var cap_le: PackedFloat32Array = [4.88, 4.93, 4.99, 5.08]
	var cap_te: PackedFloat32Array = [5.62, 5.57, 5.50, 5.40]
	var cap_t: PackedFloat32Array = [1.0, 0.85, 0.6, 0.3]
	for k in 4:
		var sec := _fin_sec(cap_y[k], cap_le[k], cap_te[k], 0.0, 1.0, cap_t[k])
		sec["u1"] = 1.0
		sec["le"] = Vector3(0.0, cap_y[k] + 0.005, cap_le[k])
		cap.append(sec)
	foil_panel(cap, 25, false, true, true)
	# Rudder.
	b.bone = ID.B_RUDDER
	var ru: Array = []
	for y: float in [0.04, 0.16, 0.28, 0.50, 0.75, 1.0, 1.25, 1.39]:
		var le := _fin_le(y) if y >= 0.28 else _fin_aero_le(y)
		ru.append(_fin_sec(y, le, _fin_te(y), _fin_hinge(y) + gap, _fin_te(y)))
	foil_panel(ru, 7, true, true, true)
	var rf := hinge_frame(ru, Vector3.FORWARD)
	# Hinge frame for the rudder: local Y along the hinge (up), X to the right.
	var hy := (foil_pt(ru[ru.size() - 1], (ru[ru.size() - 1] as Dictionary)["u0"], 0.0)
		- foil_pt(ru[0], (ru[0] as Dictionary)["u0"], 0.0)).normalized()
	var hx := Vector3.RIGHT
	var hz := hx.cross(hy).normalized()
	rest[ID.B_RUDDER] = Transform3D(Basis(hx, hy, hz), rf.origin)
	b.flag = ID.L_NONE
	b.bone = ID.B_ROOT


# =============================================================================================
# Landing gear
# =============================================================================================

func _spat(center: Vector3, scale: float, col: Color) -> void:
	var zr: PackedFloat32Array = [-0.42, -0.39, -0.33, -0.24, -0.12, 0.04, 0.18, 0.30, 0.40, 0.46]
	var w: PackedFloat32Array = [0.015, 0.055, 0.09, 0.115, 0.13, 0.13, 0.12, 0.09, 0.05, 0.012]
	var top: PackedFloat32Array = [0.12, 0.155, 0.19, 0.215, 0.235, 0.24, 0.225, 0.19, 0.13, 0.10]
	var bot: PackedFloat32Array = [0.04, -0.01, -0.05, -0.085, -0.105, -0.11, -0.10, -0.06, 0.0, 0.05]
	var rows: Array = []
	for k in zr.size():
		var ring := PackedVector3Array()
		var yc := (top[k] + bot[k]) * 0.5
		var hh := (top[k] - bot[k]) * 0.5
		for q in 16:
			var a := TAU * float(q) / 16.0
			var c := cos(a)
			var s := sin(a)
			var x := w[k] * signf(c) * pow(absf(c), 0.8)
			var y := yc + hh * signf(s) * pow(absf(s), 0.8)
			ring.append(center + Vector3(x, y, zr[k]) * scale)
		rows.append(ring)
	var cols: Array = []
	for r in rows:
		cols.append(col)
	b.grid(rows, true, cols)
	b.fan(rows[0], _centroid(rows[0]), Vector3.FORWARD, col)
	b.fan(rows[rows.size() - 1], _centroid(rows[rows.size() - 1]), Vector3.BACK, col)


func _wheel(center: Vector3, radius: float, width: float) -> void:
	var hw := width * 0.5
	var rim := radius * 0.58
	var prof := PackedVector2Array([Vector2(-hw * 0.8, rim), Vector2(-hw, radius * 0.78),
		Vector2(-hw * 0.93, radius * 0.92), Vector2(-hw * 0.6, radius * 0.99), Vector2(0.0, radius),
		Vector2(hw * 0.6, radius * 0.99), Vector2(hw * 0.93, radius * 0.92), Vector2(hw, radius * 0.78),
		Vector2(hw * 0.8, rim)])
	b.surface(ID.S_METAL)
	b.revolve(center, Vector3.RIGHT, Vector3.UP, prof, 22, RUBBER)
	for sx: float in [-1.0, 1.0]:
		# Hub: dished wheel half with a raised centre and a ring of bolts.
		var hp := PackedVector2Array([Vector2(sx * hw * 0.8, rim), Vector2(sx * hw * 0.86, rim * 0.8),
			Vector2(sx * hw * 0.82, rim * 0.55), Vector2(sx * hw * 0.95, rim * 0.42), Vector2(sx * hw * 1.0, rim * 0.2)])
		b.revolve(center, Vector3.RIGHT, Vector3.UP, hp, 14, HUB)
		var ring := PackedVector3Array()
		for q in 10:
			var a := TAU * float(q) / 10.0
			ring.append(center + Vector3(sx * hw * 1.0, cos(a) * rim * 0.2, sin(a) * rim * 0.2))
		b.fan(ring, center + Vector3(sx * hw * 1.02, 0.0, 0.0), Vector3(sx, 0, 0), HUB)
		for q in 6:
			var a2 := TAU * (float(q) + 0.5) / 6.0
			b.box(Transform3D(Basis.IDENTITY, center + Vector3(sx * hw * 0.93, cos(a2) * rim * 0.62, sin(a2) * rim * 0.62)),
				Vector3(0.012, 0.012, 0.012), Color(0.4, 0.4, 0.42))
	b.surface(ID.S_PAINT)


func _gear() -> void:
	b.surface(ID.S_PAINT)
	b.bone = ID.B_ROOT
	# Main gear: tapered spring-steel legs, spats, wheels.
	for sgn: float in [-1.0, 1.0]:
		var axle := Vector3(sgn * 1.25, -1.01, 0.35)
		var p0 := Vector3(sgn * 0.42, -0.60, 0.36)
		var p1 := Vector3(sgn * 1.13, -0.97, 0.36)
		var path := PackedVector3Array()
		var ra := PackedFloat32Array()
		var rb := PackedFloat32Array()
		for k in 6:
			var f := float(k) / 5.0
			var p := p0.lerp(p1, f)
			p.y += 0.04 * sin(f * PI)
			path.append(p)
			ra.append(lerpf(0.055, 0.036, f))
			rb.append(0.016)
		b.tube(path, ra, rb, 8, Vector3.BACK, true, WHITE)
		# Spat + wheel ride on a gear bone that follows the spring-leg deflection.
		var gb := ID.B_GEAR_L if sgn < 0.0 else ID.B_GEAR_R
		rest[gb] = Transform3D(Basis.IDENTITY, axle)
		b.bone = gb
		b.flag = ID.L_SPAT
		_spat(axle, 1.0, WHITE)
		b.flag = ID.L_NONE
		var wb := ID.B_WHEEL_L if sgn < 0.0 else ID.B_WHEEL_R
		rest[wb] = Transform3D(Basis.IDENTITY, axle)
		b.bone = wb
		_wheel(axle, 0.19, 0.15)
		b.bone = ID.B_ROOT
	# Nose gear: steerable oleo + fork + spat, wheel on a child bone.
	var steer := Vector3(0.0, -0.80, -1.61)
	rest[ID.B_NOSE_STEER] = Transform3D(Basis.IDENTITY, steer)
	var naxle := Vector3(0.0, -1.04, -1.60)
	rest[ID.B_NOSE_WHEEL] = Transform3D(Basis.IDENTITY, naxle)
	b.bone = ID.B_NOSE_STEER
	b.tube(PackedVector3Array([Vector3(0, -0.48, -1.63), Vector3(0, -0.74, -1.615)]),
		PackedFloat32Array([0.05, 0.05]), PackedFloat32Array([0.05, 0.05]), 12, Vector3.RIGHT, true, WHITE)
	b.surface(ID.S_METAL)
	b.tube(PackedVector3Array([Vector3(0, -0.74, -1.615), Vector3(0, -0.87, -1.61)]),
		PackedFloat32Array([0.032, 0.032]), PackedFloat32Array([0.032, 0.032]), 12, Vector3.RIGHT, true, CHROME)
	# Torque links.
	b.box(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-35.0)), Vector3(0, -0.75, -1.56)),
		Vector3(0.02, 0.10, 0.02), CHROME)
	b.box(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(35.0)), Vector3(0, -0.83, -1.56)),
		Vector3(0.02, 0.10, 0.02), CHROME)
	b.surface(ID.S_PAINT)
	b.box(Transform3D(Basis.IDENTITY, Vector3(0, -0.885, -1.605)), Vector3(0.20, 0.04, 0.07), WHITE)
	b.flag = ID.L_SPAT
	_spat(naxle + Vector3(0, 0.0, 0.02), 0.78, WHITE)
	b.flag = ID.L_NONE
	b.bone = ID.B_NOSE_WHEEL
	_wheel(naxle, 0.16, 0.12)
	b.bone = ID.B_ROOT


# =============================================================================================
# Propeller and spinner
# =============================================================================================

func _prop() -> void:
	var pc := ID.PROP_CENTER
	# Spinner (static, rotationally symmetric).
	b.surface(ID.S_PAINT)
	b.bone = ID.B_ROOT
	var prof := PackedVector2Array()
	for k in 11:
		var f := float(k) / 10.0
		prof.append(Vector2(f * 0.36, 0.175 * pow(maxf(1.0 - f * f, 0.0), 0.55)))
	b.revolve(Vector3(0.0, pc.y, -2.25), Vector3.FORWARD, Vector3.UP, prof, 24, BLUE)
	var back := PackedVector3Array()
	for q in 24:
		var a := TAU * float(q) / 24.0
		back.append(Vector3(cos(a) * 0.175, pc.y + sin(a) * 0.175, -2.25))
	b.fan(back, Vector3(0.0, pc.y, -2.25), Vector3.BACK, BLUE)
	# Blades (two, clockwise seen from the cockpit).
	rest[ID.B_PROP] = Transform3D(Basis.IDENTITY, pc)
	b.bone = ID.B_PROP
	b.surface(ID.S_METAL)
	var rs: PackedFloat32Array = [0.10, 0.16, 0.24, 0.34, 0.45, 0.56, 0.67, 0.77, 0.85, 0.91, 0.945, 0.965]
	var cs: PackedFloat32Array = [0.05, 0.055, 0.11, 0.13, 0.14, 0.145, 0.142, 0.132, 0.115, 0.09, 0.06, 0.02]
	var ts: PackedFloat32Array = [0.05, 0.045, 0.03, 0.024, 0.019, 0.016, 0.014, 0.012, 0.011, 0.010, 0.009, 0.006]
	for blade in 2:
		var rot := Basis(Vector3.BACK, PI * float(blade))
		var rows: Array = []
		var cols: Array = []
		for k in rs.size():
			var r := rs[k]
			var beta := atan(1.5 / (TAU * maxf(r, 0.24)))
			var cdir := Vector3(cos(beta), 0.0, -sin(beta))   # towards the leading edge
			var ndir := Vector3(sin(beta), 0.0, cos(beta))    # towards the (black) rear face
			var ring := PackedVector3Array()
			var rc := PackedColorArray()
			for q in 12:
				var a := TAU * float(q) / 12.0
				var cc := cos(a)
				var ss := sin(a)
				var off := cdir * (cs[k] * 0.5 * cc) + ndir * (ts[k] * 0.5 * ss)
				# Flat rear face, cambered front face.
				if ss > 0.0:
					off = cdir * (cs[k] * 0.5 * cc) + ndir * (ts[k] * 0.15 * ss)
				ring.append(pc + rot * (Vector3(0.0, r, 0.0) + off))
				var col := ALU if ss <= 0.0 else BLACK_PAINT
				if r > 0.90:
					col = Color(0.95, 0.80, 0.10, 0.5)
				elif r > 0.875:
					col = Color(0.75, 0.12, 0.1, 0.5)
				rc.append(col)
			rows.append(ring)
			cols.append(rc)
		b.grid(rows, true, cols)
		var tip: PackedVector3Array = rows[rows.size() - 1]
		b.fan(tip, _centroid(tip), rot * Vector3.UP, Color(0.95, 0.80, 0.10, 0.5))
	# Translucent disc for high rpm (shader draws blur + faint blade streaks).
	rest[ID.B_DISC] = Transform3D(Basis.IDENTITY, pc)
	b.bone = ID.B_DISC
	b.surface(ID.S_DISC)
	var R := 0.985
	var inner := PackedInt32Array()
	var outer := PackedInt32Array()
	for q in 40:
		var a := TAU * float(q) / 40.0
		var d := Vector2(cos(a), sin(a))
		var p_in := pc + Vector3(d.x * 0.17, d.y * 0.17, -0.005)
		var p_out := pc + Vector3(d.x * R, d.y * R, -0.005)
		inner.append(b.vertex(p_in, Vector3.FORWARD, Color.WHITE, d * (0.17 / R)))
		outer.append(b.vertex(p_out, Vector3.FORWARD, Color.WHITE, d))
	for q in 40:
		var q1 := (q + 1) % 40
		b.quad(inner[q], outer[q], outer[q1], inner[q1])
	b.surface(ID.S_PAINT)
	b.bone = ID.B_ROOT


# =============================================================================================
# Small details: antennas, pitot, exhaust, steps, door handles
# =============================================================================================

func _details() -> void:
	b.bone = ID.B_ROOT
	b.surface(ID.S_PAINT)
	# Com antennas on top of the wing carry-through and one on the belly.
	for z: float in [0.25, 0.75]:
		var wtop := foil_pt(wing_sec(0.0, 1.0, 0.0, 1.0), (z - WING_ROOT_LE) / 1.63, 1.0)
		b.box(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-25.0)), wtop + Vector3(0, 0.11, 0.03)),
			Vector3(0.012, 0.24, 0.07), WHITE)
	b.box(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-30.0)), Vector3(0, -0.72, 1.3)),
		Vector3(0.01, 0.12, 0.05), WHITE)
	# Exhaust stack under the right side of the cowling.
	b.surface(ID.S_METAL)
	b.tube(PackedVector3Array([Vector3(0.14, -0.50, -1.80), Vector3(0.15, -0.60, -1.68),
		Vector3(0.16, -0.63, -1.52)]), PackedFloat32Array([0.028, 0.028, 0.026]),
		PackedFloat32Array([0.028, 0.028, 0.026]), 8, Vector3.RIGHT, true, Color(0.35, 0.33, 0.31))
	# Pitot tube under the left wing.
	var ws := wing_sec(3.6, -1.0, 0.0, 1.0)
	var pp := foil_pt(ws, 0.18, -1.0)
	b.tube(PackedVector3Array([pp + Vector3(0, 0.02, 0), pp + Vector3(0, -0.09, 0.0),
		pp + Vector3(0, -0.09, -0.16)]), PackedFloat32Array([0.008, 0.008, 0.006]),
		PackedFloat32Array([0.008, 0.008, 0.006]), 6, Vector3.RIGHT, true, CHROME)
	# Wing details: flush fuel caps (top, near the root), stall-warning inlet in the left
	# leading edge, fuel vent under the left wing, tie-down rings at the strut attach points.
	for sgn: float in [-1.0, 1.0]:
		var fsec := wing_sec(1.25, sgn, 0.0, 1.0)
		var fc := foil_pt(fsec, 0.22, 1.0)
		var fn: Vector3 = fsec["td"]
		b.surface(ID.S_METAL)
		b.revolve(fc - fn * 0.004, fn, Vector3.FORWARD, PackedVector2Array([Vector2(0.0, 0.045), Vector2(0.006, 0.044),
			Vector2(0.009, 0.036)]), 14, Color(0.55, 0.56, 0.58))
		b.fan(_ring_around(fc + fn * 0.009, fn, 0.036, 14), fc + fn * 0.0095, fn, Color(0.62, 0.63, 0.65))
		b.box(Transform3D(_basis_from_normal(fn), fc + fn * 0.012), Vector3(0.05, 0.006, 0.01), Color(0.5, 0.5, 0.52))
		var ts := wing_sec(2.95, sgn, 0.0, 1.0)
		var tp := foil_pt(ts, 0.40, -1.0)
		b.tube(PackedVector3Array([tp, tp + Vector3(0, -0.035, 0.0), tp + Vector3(0, -0.035, 0.03), tp + Vector3(0, 0.0, 0.03)]),
			PackedFloat32Array([0.004, 0.004, 0.004, 0.004]), PackedFloat32Array([0.004, 0.004, 0.004, 0.004]), 5,
			Vector3.RIGHT, false, Color(0.6, 0.6, 0.62))
	var sw := wing_sec(1.55, -1.0, 0.0, 1.0)
	var swp := foil_pt(sw, 0.004, -0.2)
	b.box(Transform3D(Basis.IDENTITY, swp + Vector3(0, 0, -0.002)), Vector3(0.05, 0.012, 0.006), Color(0.05, 0.05, 0.05, 0.0))
	var vs := wing_sec(1.9, -1.0, 0.0, 1.0)
	var vp := foil_pt(vs, 0.12, -1.0)
	b.tube(PackedVector3Array([vp, vp + Vector3(0, -0.06, -0.02), vp + Vector3(0, -0.08, -0.08)]),
		PackedFloat32Array([0.005, 0.005, 0.004]), PackedFloat32Array([0.005, 0.005, 0.004]), 5, Vector3.RIGHT, true,
		Color(0.7, 0.7, 0.72))
	b.surface(ID.S_PAINT)
	# Door handles and the step on each main gear leg.
	for sgn: float in [-1.0, 1.0]:
		var hx := fuselage_side_x(0.20, 0.18)
		b.box(Transform3D(Basis.IDENTITY, Vector3(sgn * (hx + 0.008), 0.18, 0.20)),
			Vector3(0.016, 0.02, 0.12), CHROME)
		b.box(Transform3D(Basis.IDENTITY, Vector3(sgn * 0.72, -0.73, 0.36)),
			Vector3(0.12, 0.012, 0.08), Color(0.3, 0.3, 0.32))
	b.surface(ID.S_PAINT)


static func _ring_around(c: Vector3, n: Vector3, r: float, segs: int) -> PackedVector3Array:
	var bs := _basis_from_normal(n)
	var out := PackedVector3Array()
	for k in segs:
		var a := TAU * float(k) / float(segs)
		out.append(c + bs.x * (cos(a) * r) + bs.z * (sin(a) * r))
	return out


## Basis whose Y axis is `n` (X roughly along body X).
static func _basis_from_normal(n: Vector3) -> Basis:
	var y := n.normalized()
	var x := (Vector3.RIGHT - y * Vector3.RIGHT.dot(y)).normalized()
	if x.length_squared() < 0.5:
		x = (Vector3.BACK - y * Vector3.BACK.dot(y)).normalized()
	var z := x.cross(y)
	return Basis(x, y, z)


# =============================================================================================
# Navigation lights, strobes, beacon (emissive only)
# =============================================================================================

func _lights() -> void:
	b.surface(ID.S_LIGHTS)
	b.bone = ID.B_ROOT
	for sgn: float in [-1.0, 1.0]:
		var ws := wing_sec(5.40, sgn, 0.0, 1.0)
		var p := foil_pt(ws, 0.10, 0.0)
		p.x = sgn * 5.49
		var nav := Color(1.0, 0.06, 0.04, 1.0) if sgn < 0.0 else Color(0.1, 1.0, 0.3, 1.0)
		b.ellipsoid(p, Vector3(0.03, 0.028, 0.05), 8, 5, nav)
		b.ellipsoid(p + Vector3(sgn * 0.005, 0.0, 0.13), Vector3(0.025, 0.022, 0.04), 8, 5,
			Color(1.0, 1.0, 1.0, 0.6))
	b.ellipsoid(Vector3(0.0, 1.505, 5.12), Vector3(0.028, 0.03, 0.05), 8, 5, Color(1.0, 0.08, 0.04, 0.3))
	# Landing + taxi light pair in the cowling front (kind 0.8 = landing light).
	for k in 2:
		var lp := ID.LANDING_LIGHT + Vector3(0.065 * float(k), -0.012 * float(k), 0.0)
		b.ellipsoid(lp, Vector3(0.03, 0.026, 0.008), 10, 4, Color(1.0, 0.97, 0.88, 0.8))
	b.bone = ID.B_RUDDER
	b.ellipsoid(Vector3(0.0, 0.08, 5.665), Vector3(0.015, 0.02, 0.02), 8, 5, Color(1.0, 1.0, 0.95, 1.0))
	b.bone = ID.B_ROOT
	b.surface(ID.S_PAINT)
