extends RefCounted
## Pilot figure in the left seat, seen through the windows in the exterior views: shirt and
## trousers, shoulder belt, head with a cap, sunglasses and a headset with mic boom, arms
## reaching for the left yoke. The hands are bound to the yoke bone so they follow it; the
## rest stays on the root bone. Built into S_INTERIOR of its own MeshBuilder (cessna_model.gd
## renders it as the "Pilot" mesh, hidden in the cockpit view). ~3k triangles.

const ID := preload("res://scripts/aircraft/model_ids.gd")
const MB := preload("res://scripts/aircraft/model_mesh_builder.gd")
const CP := preload("res://scripts/aircraft/model_cockpit.gd")

const SKIN := Color(0.72, 0.53, 0.42)
const SHIRT := Color(0.50, 0.60, 0.74)
const SHIRT_DARK := Color(0.40, 0.48, 0.60)
const TROUSERS := Color(0.40, 0.38, 0.31)
const SHOES := Color(0.13, 0.09, 0.07)
const CAP := Color(0.11, 0.15, 0.30)
const HEADSET := Color(0.10, 0.10, 0.11)
const GLASSES := Color(0.03, 0.03, 0.035)
const BELT := Color(0.16, 0.17, 0.2)

const X := -0.28                  # seat centre line (left seat)

var b: MB
var cp: CP


func build(builder: MB) -> void:
	b = builder
	cp = CP.new()
	cp.b = builder
	b.surface(ID.S_INTERIOR)
	b.bone = ID.B_ROOT
	_body()
	_head()
	_arms()
	b.bone = ID.B_ROOT
	b.flag = 0.0


func _body() -> void:
	b.flag = CP.M_FABRIC
	# Torso leaning back with the seat (top aft), slightly tapered towards the waist.
	var tb := Basis(Vector3.RIGHT, deg_to_rad(12.0))
	var tc := Vector3(X, 0.0, -0.455)
	cp.pillow(Transform3D(tb, tc), Vector3(0.36, 0.56, 0.20), 0.42, SHIRT, 18, 11)
	# Shoulders and collar.
	cp.pillow(Transform3D(tb, tc + tb * Vector3(0.0, 0.245, 0.0)), Vector3(0.42, 0.11, 0.19), 0.6, SHIRT, 16, 7)
	cp.pillow(Transform3D(tb, tc + tb * Vector3(0.0, 0.305, 0.005)), Vector3(0.13, 0.04, 0.115), 0.7, SHIRT_DARK, 10, 5)
	# Shoulder belt across the chest (right shoulder to left hip) and the lap belt.
	var belt := PackedVector3Array()
	var ba := PackedFloat32Array()
	for k in 6:
		var t := float(k) / 5.0
		var p := Vector3(lerpf(0.13, -0.15, t), lerpf(0.22, -0.22, t), 0.0)
		belt.append(tc + tb * (p + Vector3(0.0, 0.0, -0.101 - 0.012 * sin(t * PI))))
		ba.append(0.024)
	b.tube(belt, ba, PackedFloat32Array([0.003, 0.003, 0.003, 0.003, 0.003, 0.003]), 4, Vector3.BACK, true, BELT)
	# Hips and thighs (on the cushion), shins down to the rudder pedals, shoes on the pads.
	b.flag = CP.M_FABRIC
	cp.pillow(Transform3D(Basis.IDENTITY, Vector3(X, -0.275, -0.48)), Vector3(0.38, 0.13, 0.24), 0.5, TROUSERS, 16, 7)
	for s: float in [-1.0, 1.0]:
		var hip := Vector3(X + s * 0.09, -0.27, -0.50)
		var knee := Vector3(X + s * 0.10, -0.19, -0.86)
		var ankle := Vector3(X + s * 0.08, -0.43, -1.09)
		b.tube(PackedVector3Array([hip, hip.lerp(knee, 0.5) + Vector3(0, 0.01, 0), knee]),
			PackedFloat32Array([0.078, 0.07, 0.058]), PackedFloat32Array([0.07, 0.064, 0.055]), 10, Vector3.UP, true,
			TROUSERS)
		b.tube(PackedVector3Array([knee, knee.lerp(ankle, 0.5), ankle]), PackedFloat32Array([0.056, 0.05, 0.04]),
			PackedFloat32Array([0.056, 0.05, 0.04]), 10, Vector3.UP, true, TROUSERS)
		b.flag = CP.M_LEATHER
		var sb := Basis(Vector3.RIGHT, deg_to_rad(-30.0))
		cp.pillow(Transform3D(sb, ankle + Vector3(0.0, -0.02, -0.06)), Vector3(0.085, 0.07, 0.25), 0.4, SHOES, 12, 6)
		b.flag = CP.M_FABRIC


func _head() -> void:
	var hc := Vector3(X, 0.455, -0.345)          # head centre (the cockpit eye point is in front of it)
	b.flag = CP.M_VINYL
	# Neck, head, ears and nose.
	b.tube(PackedVector3Array([Vector3(X, 0.27, -0.37), hc + Vector3(0.0, -0.06, 0.0)]),
		PackedFloat32Array([0.048, 0.045]), PackedFloat32Array([0.052, 0.048]), 10, Vector3.RIGHT, true, SKIN)
	b.ellipsoid(hc, Vector3(0.078, 0.105, 0.095), 16, 10, SKIN)
	cp.pillow(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-12.0)), hc + Vector3(0.0, -0.035, -0.092)),
		Vector3(0.026, 0.04, 0.03), 0.6, SKIN, 8, 5)
	# Cap: crown slightly larger than the skull, bill forward.
	b.flag = CP.M_FABRIC
	var crown := PackedVector2Array()
	for k in 7:
		var a := PI * 0.5 * float(k) / 6.0
		crown.append(Vector2(0.03 + sin(a) * 0.075, cos(a) * 0.088))
	b.revolve(hc + Vector3(0.0, 0.0, 0.0), Vector3.UP, Vector3.BACK, crown, 16, CAP)
	cp.pillow(Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-8.0)), hc + Vector3(0.0, 0.035, -0.125)),
		Vector3(0.15, 0.012, 0.09), 0.35, CAP, 12, 4)
	# Sunglasses: two dark reflective lenses with a bridge.
	b.flag = CP.M_METAL
	for s: float in [-1.0, 1.0]:
		cp.pillow(Transform3D(Basis(Vector3.UP, s * 0.25), hc + Vector3(s * 0.033, 0.002, -0.093)),
			Vector3(0.05, 0.03, 0.012), 0.45, GLASSES, 10, 5)
	b.tube(PackedVector3Array([hc + Vector3(-0.075, 0.006, -0.06), hc + Vector3(-0.072, 0.008, -0.088),
		hc + Vector3(0.072, 0.008, -0.088), hc + Vector3(0.075, 0.006, -0.06)]),
		PackedFloat32Array([0.003, 0.003, 0.003, 0.003]), PackedFloat32Array([0.003, 0.003, 0.003, 0.003]), 5,
		Vector3.UP, true, GLASSES)
	# Headset: band over the cap, ear cups, mic boom to the mouth.
	b.flag = CP.M_RUBBER
	var band := PackedVector3Array()
	var ra := PackedFloat32Array()
	for k in 9:
		var a := PI * float(k) / 8.0
		band.append(hc + Vector3(cos(a) * 0.098, 0.015 + sin(a) * 0.094, 0.005))
		ra.append(0.007)
	b.tube(band, PackedFloat32Array([0.018, 0.018, 0.018, 0.018, 0.018, 0.018, 0.018, 0.018, 0.018]), ra, 6,
		Vector3.BACK, true, HEADSET)
	b.flag = CP.M_PLASTIC
	for s: float in [-1.0, 1.0]:
		var cb := Basis.looking_at(Vector3(s, 0, 0), Vector3.UP)
		cp.pillow(Transform3D(cb, hc + Vector3(s * 0.093, -0.005, 0.005)), Vector3(0.075, 0.095, 0.045), 0.45,
			HEADSET, 12, 6)
	b.flag = CP.M_METAL
	var m0 := hc + Vector3(-0.11, -0.03, -0.01)
	b.tube(PackedVector3Array([m0, m0 + Vector3(0.01, -0.03, -0.06), hc + Vector3(-0.03, -0.075, -0.105)]),
		PackedFloat32Array([0.0035, 0.0035, 0.0035]), PackedFloat32Array([0.0035, 0.0035, 0.0035]), 5, Vector3.UP,
		true, Color(0.12, 0.12, 0.13))
	b.flag = CP.M_FABRIC
	b.ellipsoid(hc + Vector3(-0.025, -0.077, -0.108), Vector3(0.014, 0.013, 0.013), 8, 5, Color(0.05, 0.05, 0.05))


func _arms() -> void:
	# Shoulder -> elbow -> wrist; both hands on the horns of the left yoke.
	var yoke := Vector3(CP.YOKE_X[0], CP.YOKE_Y, CP.YOKE_Z)
	var arms := [
		[Vector3(X - 0.19, 0.235, -0.40), Vector3(X - 0.225, 0.03, -0.62), yoke + Vector3(-0.140, 0.07, 0.035), -1.0],
		[Vector3(X + 0.19, 0.235, -0.40), Vector3(X + 0.245, 0.02, -0.63), yoke + Vector3(0.140, 0.07, 0.035), 1.0],
	]
	for arm in arms:
		var sh: Vector3 = arm[0]
		var el: Vector3 = arm[1]
		var wr: Vector3 = arm[2]
		var s: float = arm[3]
		b.bone = ID.B_ROOT
		b.flag = CP.M_FABRIC
		b.tube(PackedVector3Array([sh, sh.lerp(el, 0.5), el]), PackedFloat32Array([0.058, 0.052, 0.046]),
			PackedFloat32Array([0.058, 0.052, 0.046]), 10, Vector3.UP, true, SHIRT)
		# Rolled-up sleeve, then the bare forearm.
		var cuff := el.lerp(wr, 0.12)
		b.tube(PackedVector3Array([el, cuff]), PackedFloat32Array([0.048, 0.046]), PackedFloat32Array([0.048, 0.046]),
			10, Vector3.UP, true, SHIRT_DARK)
		b.flag = CP.M_VINYL
		b.tube(PackedVector3Array([cuff, cuff.lerp(wr, 0.5), wr + (el - wr).normalized() * 0.02]),
			PackedFloat32Array([0.038, 0.034, 0.027]), PackedFloat32Array([0.036, 0.031, 0.024]), 10, Vector3.UP, true,
			SKIN)
		# Fist around the grip (follows the yoke).
		b.bone = ID.B_YOKE_L
		cp.pillow(Transform3D(Basis(Vector3.BACK, s * 0.25), wr + Vector3(s * 0.006, 0.0, -0.006)),
			Vector3(0.05, 0.085, 0.055), 0.5, SKIN, 12, 7)
	b.bone = ID.B_ROOT
