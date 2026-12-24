extends Node3D
## 3D fair-weather cumulus field: a few dozen clouds, each a cluster of camera-facing puff
## billboards in ONE MultiMesh (1 draw call, ~2 triangles per puff), shaded by
## shaders/clouds.gdshader. The field wraps around the camera (shader side), so clouds
## are everywhere and the aircraft can fly past and between them.
## Built by environment_builder.gd; set_light() is called from its set_hour().
## Quality hook: apply_graphics_quality(cfg) with cfg["clouds"] (0 = off, 0.5 = half, 1 = full).

## Knob for presets / testing: number of clouds in the 24 km tile.
static var cloud_count := 110
const TILE := 24000.0
const SEED := 9917

var material: ShaderMaterial
## The orographic summit cap read as a grey smear / dirty fog on the volcano flank in the
## day overview (critic round 10), so it is off; _build_cap() is kept for a later retry.
const SUMMIT_CAP := false
var cap_material: ShaderMaterial
var _mmi: MultiMeshInstance3D
var _cap: MultiMeshInstance3D
var _full_count := 0
var _cap_quality := 1.0
var _cap_day := 1.0


func _ready() -> void:
	material = ShaderMaterial.new()
	material.shader = load("res://shaders/clouds.gdshader")
	material.set_shader_parameter("noise_tex", WorldNoiseTextures.detail_texture())
	material.set_shader_parameter("tile", TILE)
	material.render_priority = -1
	# No cumulus over the volcano cone (it cut through them, see clouds.gdshader).
	var peak: Vector4 = Island.PEAKS[0]
	material.set_shader_parameter("clear_zone", Vector4(peak.x, peak.y, peak.z, peak.z * 1.5))
	_build()
	if SUMMIT_CAP:
		_build_cap()


## Cloud bases at 950-1150 m, well above the 437 m summit: lower (720 m) puffs seen from
## the usual 1-1.5 km overview heights sat right on the volcano flank and read as a blob /
## grey sheet hugging the slope.
func _build() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED
	var recs := PackedFloat32Array()
	var puffs := 0
	# Clouds sorted from big to small so the big towers are drawn first (behind) within the
	# blend order; the soft puffs hide most residual ordering errors.
	var clouds: Array = []
	for i in cloud_count:
		var c := Vector3(rng.randf_range(-TILE * 0.5, TILE * 0.5), rng.randf_range(950.0, 1150.0),
			rng.randf_range(-TILE * 0.5, TILE * 0.5))
		var size := rng.randf_range(0.6, 1.0)
		if rng.randf() < 0.3:
			size *= rng.randf_range(1.4, 2.1)       # a few towering cumulus
		clouds.append([c, size])
	clouds.sort_custom(func(a, b): return a[1] > b[1])
	for cl in clouds:
		var c: Vector3 = cl[0]
		var size: float = cl[1]
		var w := 380.0 * size * rng.randf_range(0.8, 1.3)
		var hgt := 260.0 * size * rng.randf_range(0.8, 1.4)
		var n := int(10 + 18 * size)
		var pts: Array = []
		for k in n:
			var t := rng.randf()
			# Dome: wide at the base, narrowing to the top.
			var hy := pow(t, 0.8)
			var rad := w * (1.0 - 0.6 * hy) * sqrt(rng.randf())
			var a := rng.randf() * TAU
			var pr := lerpf(150.0, 95.0, hy) * size * rng.randf_range(0.7, 1.25)
			var p := c + Vector3(cos(a) * rad, hy * hgt + pr * 0.35, sin(a) * rad * 0.8)
			pts.append([p, hy, pr])
		# Base layer: flat row of puffs along the cloud base.
		for k in int(4 + 5 * size):
			var a2 := rng.randf() * TAU
			var rad2 := w * 0.7 * sqrt(rng.randf())
			var pr2 := 140.0 * size * rng.randf_range(0.8, 1.2)
			pts.append([c + Vector3(cos(a2) * rad2, pr2 * 0.3, sin(a2) * rad2 * 0.8), 0.0, pr2])
		# Draw low/inner puffs first, high puffs last (they are usually in front from below).
		pts.sort_custom(func(a, b): return a[1] < b[1])
		for pp in pts:
			var p: Vector3 = pp[0]
			var r: float = pp[2]
			recs.append_array([1, 0, 0, p.x, 0, 1, 0, p.y, 0, 0, 1, p.z,
				1, 1, 1, 1, rng.randf(), float(pp[1]), r, rng.randf()])
			puffs += 1
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = quad
	mm.instance_count = puffs
	mm.buffer = recs
	_full_count = puffs
	_mmi = MultiMeshInstance3D.new()
	_mmi.name = "CloudPuffs"
	_mmi.multimesh = mm
	_mmi.material_override = material
	_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Positions are wrapped around the camera in the shader: never cull.
	_mmi.extra_cull_margin = 16384.0
	_mmi.custom_aabb = AABB(Vector3(-TILE, 0.0, -TILE), Vector3(TILE * 2.0, 3000.0, TILE * 2.0))
	add_child(_mmi)


## Orographic cloud cap: a stationary cumulus sitting on the volcano summit, trailing a
## little downwind (west). Same puff shader, but not wrapped and not drifting.
func _build_cap() -> void:
	cap_material = material.duplicate() as ShaderMaterial
	cap_material.set_shader_parameter("tile", 1.0e6)
	cap_material.set_shader_parameter("drift", Vector2.ZERO)
	var peak: Vector4 = Island.PEAKS[0]
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED + 1
	var recs := PackedFloat32Array()
	# Built like the drifting cumulus (dome on a flat base) so it reads as a white summit
	# cloud, not fog. Base ~130 m above the rim (>= 520 m: clear of the crater egg), centred
	# slightly downwind (west).
	var c := Vector3(peak.x - 120.0, peak.w + 130.0, peak.y)
	var size := 1.25
	var w := 360.0
	var hgt := 300.0
	var pts: Array = []
	for k in 34:
		var t := rng.randf()
		var hy := pow(t, 0.8)
		var rad := w * (1.0 - 0.6 * hy) * sqrt(rng.randf())
		var a := rng.randf() * TAU
		var pr := lerpf(150.0, 95.0, hy) * size * rng.randf_range(0.7, 1.2)
		pts.append([c + Vector3(cos(a) * rad * 1.3, hy * hgt + pr * 0.35, sin(a) * rad * 0.8), hy, pr])
	for k in 10:
		var a2 := rng.randf() * TAU
		var rad2 := w * 0.75 * sqrt(rng.randf())
		var pr2 := 140.0 * size * rng.randf_range(0.8, 1.2)
		pts.append([c + Vector3(cos(a2) * rad2 * 1.3, pr2 * 0.3, sin(a2) * rad2 * 0.8), 0.0, pr2])
	pts.sort_custom(func(p1, p2): return p1[1] < p2[1])
	for pp in pts:
		var p: Vector3 = pp[0]
		recs.append_array([1, 0, 0, p.x, 0, 1, 0, p.y, 0, 0, 1, p.z, 1, 1, 1, 1,
			rng.randf(), float(pp[1]), float(pp[2]), rng.randf()])
	var n := pts.size()
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = quad
	mm.instance_count = n
	mm.buffer = recs
	_cap = MultiMeshInstance3D.new()
	_cap.name = "CloudCap"
	_cap.multimesh = mm
	_cap.material_override = cap_material
	_cap.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_cap.extra_cull_margin = 400.0
	add_child(_cap)


## Sun direction (towards the sun), sun colour, sky colours and day factor (0 night .. 1 day).
func set_light(to_sun: Vector3, sun_col: Color, zenith: Color, horizon: Color, day: float, warm: float) -> void:
	if material == null:
		return
	material.set_shader_parameter("sun_dir", to_sun)
	material.set_shader_parameter("sun_color", sun_col)
	var lit := Color(1.0, 0.98, 0.95).lerp(Color(1.0, 0.78, 0.55), warm)
	var shade := Color(0.66, 0.72, 0.82).lerp(Color(0.62, 0.52, 0.60), warm)
	var base := shade.lerp(zenith, 0.3).darkened(0.3)
	var k := lerpf(0.12, 1.0, day)
	material.set_shader_parameter("lit_color", lit * k)
	material.set_shader_parameter("shade_color", shade * k)
	material.set_shader_parameter("base_color", base * k)
	if cap_material:
		for prm in ["sun_dir", "sun_color", "lit_color", "shade_color", "base_color"]:
			cap_material.set_shader_parameter(prm, material.get_shader_parameter(prm))
	# The summit cap is a daytime (convective) cloud; at night it would hang dark over the
	# crater and hide the UFO there.
	_cap_day = day
	_update_cap()


func _update_cap() -> void:
	if _cap:
		_cap.visible = _cap_quality > 0.01 and _cap_day > 0.35


func apply_graphics_quality(cfg: Dictionary) -> void:
	if _mmi == null:
		return
	var q := float(cfg.get("clouds", 1.0))
	_mmi.visible = q > 0.01
	_cap_quality = q
	_update_cap()
	# Clouds were emitted big-first: dropping the tail removes small clouds first.
	_mmi.multimesh.visible_instance_count = -1 if q >= 0.99 else int(_full_count * clampf(q, 0.0, 1.0))
