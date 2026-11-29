class_name GraphicsSettings
extends RefCounted
## Graphics quality presets (LOW / MEDIUM / HIGH / ULTRA), persisted in user://settings.cfg
## section [graphics] (read-modify-write: the [telemetry] section of the same file is kept).
##
## Usage (main.gd, after all modules are built):
##     GraphicsSettings.apply(self)
## Runtime change (pause menu):
##     GraphicsSettings.set_preset(GraphicsSettings.Preset.LOW, main_node)
##
## Everything works on the already built world, so a preset can be switched at any time:
## the world builders need no knobs. The first time a value is touched its built value is
## remembered (object meta "gfx_base_*"), so HIGH restores exactly what the builders made
## and the presets scale relative to it (the visual tuning stays in the builder scripts).
##
## Vegetation density is thinned per instance with a deterministic position hash: every
## MultiMesh is reordered once into 64 hash buckets and `visible_instance_count` cuts the
## tail, so near meshes and far impostors drop the *same* plants and no GPU work is spent
## on the hidden ones (only done when a preset with density < 1 is first applied).
##
## Module hook: any node under `root` with a method
##     func apply_graphics_quality(cfg: Dictionary) -> void
## gets the preset table entry (plus "preset" = name) after the built-in knobs ran, so world
## modules can scale their own extras (e.g. cfg["clouds"] 0 = off / cheap, 1 = full, or
## cfg["veg_density"]). HIGH must leave a module at its built look.
##
## First start: Intel / software GPUs get LOW, NVIDIA / AMD get HIGH, anything else MEDIUM.
## `--gfx=low|medium|high|ultra` on the command line (after `--`) overrides for one run
## without saving.

enum Preset { LOW, MEDIUM, HIGH, ULTRA }

const SETTINGS_PATH := "user://settings.cfg"
const SECTION := "graphics"
const PRESET_KEYS: Array[String] = ["low", "medium", "high", "ultra"]
const PRESET_LABELS: Array[String] = ["Low (integrated GPU)", "Medium", "High", "Ultra"]
const DENSITY_BUCKETS := 64

## Preset table. Factors (*_scale, fog_density) are relative to what the builders made;
## absolute values are used as given. `null` keeps the built value.
## ssao / ssil are Forward+ only (Compatibility ignores them). tex_detail = distance (m) up
## to which the terrain samples its photo textures, tex_normals = terrain normal-map range
## (0 = no normal taps, halves the texture fetches on LOW).
const PRESETS := {
	Preset.LOW: {
		"shadows": false, "shadow_distance": null, "shadow_splits": 2, "shadow_atlas": 2048,
		"soft_shadow_quality": RenderingServer.SHADOW_QUALITY_HARD,
		"msaa": Viewport.MSAA_DISABLED, "fxaa": false, "render_scale": 0.8,
		"veg_density": 0.5, "veg_distance": 0.6, "terrain_lod": 0.55,
		"glow": false, "camera_far": 12000.0, "fog_density": 1.8, "ssao": false, "clouds": 0.0,
		"ssil": false, "tex_detail": 900.0, "tex_normals": 0.0,
	},
	Preset.MEDIUM: {
		"shadows": true, "shadow_distance": 250.0, "shadow_splits": 2, "shadow_atlas": 2048,
		"soft_shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_VERY_LOW,
		"msaa": Viewport.MSAA_DISABLED, "fxaa": true, "render_scale": 1.0,
		"veg_density": 0.75, "veg_distance": 0.8, "terrain_lod": 0.75,
		"glow": true, "camera_far": 20000.0, "fog_density": 1.2, "ssao": false, "clouds": 0.5,
		"ssil": false, "tex_detail": 1500.0, "tex_normals": 250.0,
	},
	Preset.HIGH: {
		"shadows": true, "shadow_distance": null, "shadow_splits": 2, "shadow_atlas": 4096,
		"soft_shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_LOW,
		"msaa": Viewport.MSAA_2X, "fxaa": false, "render_scale": 1.0,
		"veg_density": 1.0, "veg_distance": 1.0, "terrain_lod": 1.0,
		"glow": true, "camera_far": null, "fog_density": 1.0, "ssao": true, "clouds": 1.0,
		"ssil": false, "tex_detail": null, "tex_normals": null,
	},
	Preset.ULTRA: {
		"shadows": true, "shadow_distance": 600.0, "shadow_splits": 4, "shadow_atlas": 4096,
		"soft_shadow_quality": RenderingServer.SHADOW_QUALITY_SOFT_MEDIUM,
		"msaa": Viewport.MSAA_4X, "fxaa": false, "render_scale": 1.0,
		"veg_density": 1.0, "veg_distance": 1.35, "terrain_lod": 1.4,
		"glow": true, "camera_far": null, "fog_density": 1.0, "ssao": true, "clouds": 1.0,
		"ssil": true, "tex_detail": 3200.0, "tex_normals": 700.0,
	},
}

static var current: Preset = Preset.HIGH
static var auto_detected := false     ## true when the preset came from GPU detection
static var _loaded := false
static var _cli_override := false


# --------------------------------------------------------------------- API ---

## Loads the saved preset (or detects one on first start) and applies it to the built
## world under `root` (normally the Main node). Safe to call more than once.
static func apply(root: Node) -> void:
	ensure_loaded()
	apply_preset(root, current)


## Changes the preset, applies it now and saves it (unless `save` is false).
static func set_preset(p: Preset, root: Node = null, save := true) -> void:
	ensure_loaded()
	current = p
	auto_detected = false
	if root != null:
		apply_preset(root, p)
	if save:
		_save()


static func preset_name(p: int = -1) -> String:
	return PRESET_KEYS[clampi(current if p < 0 else p, 0, PRESET_KEYS.size() - 1)]


static func preset_label(p: int = -1) -> String:
	return PRESET_LABELS[clampi(current if p < 0 else p, 0, PRESET_LABELS.size() - 1)]


## Preset index for a name ("low", "MEDIUM", ...), or -1.
static func preset_from_name(n: String) -> int:
	return PRESET_KEYS.find(n.strip_edges().to_lower())


## "NVIDIA GeForce GTX 965M (NVIDIA Corporation), gl_compatibility" — for menus / logs.
static func adapter_description() -> String:
	return "%s (%s), %s" % [RenderingServer.get_video_adapter_name(),
		RenderingServer.get_video_adapter_vendor(), RenderingServer.get_current_rendering_method()]


## Sensible default for the GPU this runs on.
static func detect_preset() -> Preset:
	var vendor := RenderingServer.get_video_adapter_vendor().to_lower()
	var adapter := RenderingServer.get_video_adapter_name().to_lower()
	var both := vendor + " " + adapter
	if both.contains("intel") or both.contains("llvmpipe") or both.contains("software") \
			or both.contains("swiftshader") or both.contains("microsoft basic"):
		return Preset.LOW
	if both.contains("nvidia") or both.contains("geforce") or both.contains("amd") \
			or both.contains("ati ") or both.contains("radeon"):
		return Preset.HIGH
	return Preset.MEDIUM


static func ensure_loaded() -> void:
	if _loaded:
		return
	_loaded = true
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--gfx="):
			var i := preset_from_name(a.substr(6))
			if i >= 0:
				current = i as Preset
				_cli_override = true
				return
	var cfg := ConfigFile.new()
	var saved := -1
	if cfg.load(SETTINGS_PATH) == OK:
		saved = preset_from_name(str(cfg.get_value(SECTION, "preset", "")))
	if saved >= 0:
		current = saved as Preset
		return
	current = detect_preset()
	auto_detected = true
	_save()


## Read-modify-write so other sections ([telemetry]) are never clobbered.
static func _save() -> void:
	if _cli_override:
		return
	var cfg := ConfigFile.new()
	var err := cfg.load(SETTINGS_PATH)
	if err != OK and err != ERR_FILE_NOT_FOUND:
		push_warning("GraphicsSettings: %s unreadable (%s), not saving" % [SETTINGS_PATH, error_string(err)])
		return
	cfg.set_value(SECTION, "preset", preset_name())
	cfg.set_value(SECTION, "adapter", RenderingServer.get_video_adapter_name())
	cfg.save(SETTINGS_PATH)


# ------------------------------------------------------------------- apply ---

static func apply_preset(root: Node, p: Preset) -> void:
	if root == null or not root.is_inside_tree():
		return
	var cfg: Dictionary = PRESETS[p]
	var forward_plus := RenderingServer.get_current_rendering_method() == "forward_plus"
	_apply_viewport(root.get_viewport(), cfg, forward_plus)
	for n in root.find_children("*", "DirectionalLight3D", true, false):
		_apply_sun(n as DirectionalLight3D, cfg)
	for n in root.find_children("*", "WorldEnvironment", true, false):
		var we := n as WorldEnvironment
		if we.environment:
			_apply_environment(we.environment, cfg, forward_plus)
	var cam := root.get_viewport().get_camera_3d()
	if cam:
		var far0: float = _base(cam, "far")
		cam.far = far0 if cfg["camera_far"] == null else minf(far0, float(cfg["camera_far"]))
	var island := root.get_node_or_null("Island")
	if island:
		_apply_terrain(island, float(cfg["terrain_lod"]))
		_apply_terrain_textures(island, cfg)
	var veg := root.get_node_or_null("Vegetation")
	if veg:
		_apply_vegetation(veg, float(cfg["veg_density"]), float(cfg["veg_distance"]))
	var hook_cfg := cfg.duplicate()
	hook_cfg["preset"] = preset_name(p)
	for n in root.find_children("*", "", true, false):
		if n.has_method("apply_graphics_quality"):
			n.call("apply_graphics_quality", hook_cfg)
	print("GraphicsSettings: preset %s on %s" % [preset_name(p), adapter_description()])


static func _apply_viewport(vp: Viewport, cfg: Dictionary, forward_plus: bool) -> void:
	vp.msaa_3d = cfg["msaa"] as Viewport.MSAA
	# FXAA only exists in Forward+ / Mobile (Compatibility prints a warning and ignores it).
	var fxaa: bool = bool(cfg["fxaa"]) and forward_plus
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if fxaa else Viewport.SCREEN_SPACE_AA_DISABLED
	var s: float = cfg["render_scale"]
	vp.scaling_3d_scale = s
	# FSR 1 needs Forward+ / Mobile; Compatibility only has bilinear scaling.
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if forward_plus and s < 0.999 \
		else Viewport.SCALING_3D_MODE_BILINEAR
	if forward_plus and s < 0.999:
		vp.fsr_sharpness = 0.4


static func _apply_sun(sun: DirectionalLight3D, cfg: Dictionary) -> void:
	var enabled0: bool = _base(sun, "shadow_enabled")
	var dist0: float = _base(sun, "directional_shadow_max_distance")
	var mode0: int = _base(sun, "directional_shadow_mode")
	sun.shadow_enabled = enabled0 and bool(cfg["shadows"])
	sun.directional_shadow_max_distance = dist0 if cfg["shadow_distance"] == null else float(cfg["shadow_distance"])
	var splits: int = cfg["shadow_splits"]
	if splits >= 4:
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	else:
		sun.directional_shadow_mode = mode0 as DirectionalLight3D.ShadowMode
	RenderingServer.directional_shadow_atlas_set_size(int(cfg["shadow_atlas"]), true)
	RenderingServer.directional_soft_shadow_filter_set_quality(cfg["soft_shadow_quality"] as RenderingServer.ShadowQuality)


static func _apply_environment(env: Environment, cfg: Dictionary, forward_plus: bool) -> void:
	var glow0: bool = _base(env, "glow_enabled")
	var fog0: float = _base(env, "fog_density")
	var ssao0: bool = _base(env, "ssao_enabled")
	var ssil0: bool = _base(env, "ssil_enabled")
	env.glow_enabled = glow0 and bool(cfg["glow"])
	env.fog_density = fog0 * float(cfg["fog_density"])
	# SSAO is a Forward+ effect (Compatibility ignores it); subtle, large-radius AO only.
	if forward_plus and bool(cfg["ssao"]):
		env.ssao_enabled = true
		env.ssao_radius = 2.0
		env.ssao_intensity = 1.2
	else:
		env.ssao_enabled = ssao0
	# SSIL: green bounce light under the canopy and warm bounce off sand / runway (Forward+).
	if forward_plus and bool(cfg.get("ssil", false)):
		env.ssil_enabled = true
		env.ssil_radius = 6.0
		env.ssil_intensity = 0.8
	else:
		env.ssil_enabled = ssil0


## Terrain chunks: LOD0 "Chunk_x_z" ends / LOD1 "Chunk_x_z_far" begins at the LOD distance.
static func _apply_terrain(island: Node, lod_scale: float) -> void:
	for c in island.get_children():
		var gi := c as GeometryInstance3D
		if gi == null:
			continue
		if String(gi.name).ends_with("_far"):
			var b0: float = _base(gi, "visibility_range_begin")
			if b0 > 0.0:
				gi.visibility_range_begin = b0 * lod_scale
		else:
			var e0: float = _base(gi, "visibility_range_end")
			if e0 > 0.0:
				gi.visibility_range_end = e0 * lod_scale


## Terrain photo-texture range and normal-map range (terrain.gdshader uniforms).
static func _apply_terrain_textures(island: Node, cfg: Dictionary) -> void:
	var done := {}
	for c in island.get_children():
		var gi := c as GeometryInstance3D
		if gi == null:
			continue
		var mat := gi.material_override as ShaderMaterial
		if mat == null and gi is MeshInstance3D and (gi as MeshInstance3D).mesh \
				and (gi as MeshInstance3D).mesh.get_surface_count() > 0:
			mat = (gi as MeshInstance3D).mesh.surface_get_material(0) as ShaderMaterial
		if mat == null or done.has(mat) or mat.get_shader_parameter("tex_detail_range") == null:
			continue
		done[mat] = true
		for pair: Array in [["tex_detail_range", "tex_detail"], ["normal_range", "tex_normals"]]:
			var key: String = "gfx_base_sp_" + pair[0]
			if not mat.has_meta(key):
				mat.set_meta(key, float(mat.get_shader_parameter(pair[0])))
			var v: Variant = cfg.get(pair[1])
			mat.set_shader_parameter(pair[0], float(mat.get_meta(key)) if v == null else float(v))


## Near meshes (Palms_*, Trees_*, Bushes_*) and far impostors (FarTrees_*, FarPalms_*).
## Distances shrink by `dist` while keeping the chunk margins, so the near/far hand-over
## stays seamless; density thins instances by a position hash.
static func _apply_vegetation(veg: Node, density: float, dist: float) -> void:
	if veg.has_method("apply_vegetation_quality"):
		veg.call("apply_vegetation_quality", density, dist)
		return
	var consts: Dictionary = (veg.get_script() as Script).get_script_constant_map() if veg.get_script() else {}
	var palm_near: float = consts.get("PALM_NEAR", 0.0)
	var tree_near: float = consts.get("TREE_NEAR", 0.0)
	var bush_near: float = consts.get("BUSH_NEAR", 0.0)
	var far_range: float = consts.get("FAR_RANGE", 0.0)
	var far_palm_range := 3000.0  # vegetation.gd: far palm chunk range (literal there)
	var done_mats := {}
	for c in veg.get_children():
		var mmi := c as MultiMeshInstance3D
		if mmi == null or mmi.multimesh == null:
			continue
		var kind := String(mmi.name).get_slice("_", 0)
		var reach := 0.0
		match kind:
			"Palms": reach = palm_near
			"Trees": reach = tree_near
			"Bushes": reach = bush_near
			"FarTrees": reach = far_range
			"FarPalms": reach = far_palm_range
		var e0: float = _base(mmi, "visibility_range_end")
		if e0 > 0.0 and reach > 0.0:
			mmi.visibility_range_end = maxf(e0 - reach * (1.0 - dist), 1.0)
		_apply_density(mmi.multimesh, density)
		var mat := mmi.material_override as ShaderMaterial
		if mat == null or done_mats.has(mat):
			continue
		done_mats[mat] = true
		for param: String in ["near_range", "tree_near", "palm_near", "far_range"]:
			var v: Variant = mat.get_shader_parameter(param)
			if v == null:
				continue
			var key := "gfx_base_sp_" + param
			if not mat.has_meta(key):
				mat.set_meta(key, float(v))
			mat.set_shader_parameter(param, float(mat.get_meta(key)) * dist)


static func _apply_density(mm: MultiMesh, density: float) -> void:
	if density >= 0.999 and not mm.has_meta("gfx_bucket_ends"):
		return  # never reordered: nothing to undo
	if not mm.has_meta("gfx_bucket_ends"):
		_reorder_by_hash(mm)
	var ends: PackedInt32Array = mm.get_meta("gfx_bucket_ends")
	if density >= 0.999:
		mm.visible_instance_count = -1
		return
	var b := clampi(ceili(density * DENSITY_BUCKETS), 1, DENSITY_BUCKETS)
	mm.visible_instance_count = ends[b - 1]


## Stable counting sort of the instances into DENSITY_BUCKETS buckets of a position hash
## (same hash for a plant's near mesh and far impostor). Order inside the MultiMesh does
## not change the look, so this is invisible at density 1.
static func _reorder_by_hash(mm: MultiMesh) -> void:
	var n := mm.instance_count
	var src := mm.buffer
	var ends := PackedInt32Array()
	ends.resize(DENSITY_BUCKETS)
	if n == 0 or src.is_empty():
		ends.fill(0)
		mm.set_meta("gfx_bucket_ends", ends)
		return
	@warning_ignore("integer_division")
	var stride := src.size() / n
	var keys := PackedInt32Array()
	keys.resize(n)
	var counts := PackedInt32Array()
	counts.resize(DENSITY_BUCKETS)
	counts.fill(0)
	for i in n:
		var o := i * stride
		var k := _hash_bucket(src[o + 3], src[o + 11])
		keys[i] = k
		counts[k] += 1
	var offs := PackedInt32Array()
	offs.resize(DENSITY_BUCKETS)
	var acc := 0
	for k in DENSITY_BUCKETS:
		offs[k] = acc
		acc += counts[k]
		ends[k] = acc
	var dst := PackedFloat32Array()
	dst.resize(src.size())
	for i in n:
		var k := keys[i]
		var to := offs[k] * stride
		offs[k] += 1
		var from := i * stride
		for j in stride:
			dst[to + j] = src[from + j]
	mm.buffer = dst
	mm.set_meta("gfx_bucket_ends", ends)


static func _hash_bucket(x: float, z: float) -> int:
	var h := sin(x * 12.9898 + z * 78.233) * 43758.5453
	return clampi(int((h - floorf(h)) * DENSITY_BUCKETS), 0, DENSITY_BUCKETS - 1)


## Built value of a property, remembered the first time a preset touches the object.
static func _base(obj: Object, prop: String) -> Variant:
	var key := "gfx_base_" + prop
	if not obj.has_meta(key):
		obj.set_meta(key, obj.get(prop))
	return obj.get_meta(key)
