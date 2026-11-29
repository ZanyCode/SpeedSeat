extends Node3D
## WorldEnvironment (custom tropical sky, AgX tonemapping, subtle glow, aerial-perspective
## fog) and the sun (DirectionalLight3D, 2-split PSSM shadows within ~400 m).
## Reads the user argument --hour=<0-24> (default 17.25, low warm evening sun with long shadows).

const DEFAULT_HOUR := 17.25
const SHADOW_DISTANCE := 400.0

var sun: DirectionalLight3D
var world_environment: WorldEnvironment
var environment: Environment
var sky_material: ShaderMaterial
var hour := DEFAULT_HOUR
var clouds: Node3D
## Forward+ shades in linear space; the look was tuned on gl_compatibility (sRGB maths).
## With the same light values the lit ground comes out ~15 % darker and greyer there and
## takes more of the blue sky fill, so Forward+ gets a stronger sun, less ambient and more
## saturation (the sky pre-compensates the saturation, see sky.gdshader sat_comp).
var _fplus := RenderingServer.get_current_rendering_method() == "forward_plus"
const FP_SUN := 1.5
const FP_AMBIENT := 0.75
const FP_SATURATION := 1.25


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--hour="):
			hour = clampf(a.substr(7).to_float(), 0.0, 24.0)
	_build()
	set_hour(hour)


func _build() -> void:
	sky_material = ShaderMaterial.new()
	sky_material.shader = load("res://shaders/sky.gdshader")
	var sky := Sky.new()
	sky.sky_material = sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	sky.process_mode = Sky.PROCESS_MODE_QUALITY

	environment = Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.ambient_light_sky_contribution = 1.0
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = 1.0
	environment.tonemap_white = 6.0
	environment.tonemap_agx_white = 10.0   # default 16.3 leaves sunlit sand / clouds grey-flat

	environment.glow_enabled = true
	environment.glow_intensity = 0.35
	environment.glow_strength = 0.9
	environment.glow_bloom = 0.02
	environment.glow_hdr_threshold = 1.2
	environment.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT

	environment.fog_enabled = true
	environment.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	# Forward+ (linear) reads the same haze thinner and the far sea darker.
	# Thin: a Caribbean horizon stays crisp and blue (not a beige haze wall).
	environment.fog_density = 0.000042 * (1.2 if _fplus else 1.0)
	environment.fog_sky_affect = 0.0
	environment.fog_aerial_perspective = 0.08
	environment.fog_sun_scatter = 0.25
	environment.fog_height = 400.0
	environment.fog_height_density = 0.0

	environment.adjustment_enabled = true
	environment.adjustment_saturation = 1.12
	environment.adjustment_contrast = 1.05

	world_environment = WorldEnvironment.new()
	world_environment.environment = environment
	add_child(world_environment)

	sun = DirectionalLight3D.new()
	sun.name = "Sun"
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = SHADOW_DISTANCE
	sun.directional_shadow_split_1 = 0.15
	sun.directional_shadow_blend_splits = false
	sun.directional_shadow_fade_start = 0.85
	sun.shadow_bias = 0.15
	sun.shadow_normal_bias = 3.0
	sun.shadow_blur = 1.0
	sun.light_angular_distance = 0.5
	add_child(sun)

	clouds = (load("res://scripts/world/clouds.gd") as Script).new()
	clouds.name = "Clouds"
	add_child(clouds)


func _fp_color(c: Color) -> Color:
	if not _fplus:
		return c
	return Color(pow(c.r, 1.0 / 2.2), pow(c.g, 1.0 / 2.2), pow(c.b, 1.0 / 2.2), c.a)


## Positions the sun for a (Caribbean, summer) hour of day and adapts colours.
func set_hour(h: float) -> void:
	hour = h
	# Simple day arc: sunrise ~5:50, sunset ~18:10, passing slightly south of the zenith
	# (about 15 deg N latitude). Twilight blends smoothly into a moonlit night.
	var day_t := (h - 5.8) / 12.4
	var sun_el := 80.0 * sin(PI * day_t)
	var day := smoothstep(-7.0, 2.0, sun_el)       # 1 = day, 0 = night
	var elevation := sun_el
	var azimuth := 90.0 + 180.0 * clampf(day_t, 0.0, 1.0)  # 90 = east, 270 = west
	# The real sun azimuth, for the afterglow (the light itself swaps to the moon below).
	var sun_az := deg_to_rad(azimuth)
	var glow_dir := Vector3(sin(sun_az), 0.0, -cos(sun_az))
	if sun_el < -1.0:
		# The light follows the moon at night (high in the south).
		elevation = lerpf(55.0, 3.0, day)
		azimuth = lerpf(160.0, azimuth, day)
	# Direction towards the sun (Y up, -Z north, +X east).
	var az := deg_to_rad(azimuth)
	var el := deg_to_rad(maxf(elevation, 2.0))
	var to_sun := Vector3(sin(az) * cos(el), sin(el), -cos(az) * cos(el))
	sun.look_at_from_position(Vector3.ZERO, -to_sun, Vector3.UP if absf(to_sun.y) < 0.99 else Vector3.FORWARD)

	# Warmth: 0 at noon, 1 at the horizon.
	var warm := 1.0 - smoothstep(3.0, 45.0, maxf(sun_el, 0.0))
	var day_sun := Color(1.0, 0.97, 0.92).lerp(Color(1.0, 0.62, 0.36), warm)
	var day_zenith := Color(0.10, 0.30, 0.68).lerp(Color(0.14, 0.26, 0.52), warm)
	# Low sun warms the horizon less away from the sun (the glow band carries the colour there).
	var day_horizon := Color(0.66, 0.82, 0.95).lerp(Color(0.96, 0.70, 0.50), warm * 0.6)
	var day_energy := lerpf(1.0, 0.7, warm) * smoothstep(-2.0, 5.0, sun_el)
	var night_sun := Color(0.60, 0.70, 0.95)
	var sun_col := night_sun.lerp(day_sun, day)
	# Sky colours fade slower than the light (civil / nautical twilight) into a deep blue.
	var sky_day := smoothstep(-12.0, 2.0, sun_el)
	var zenith := Color(0.02, 0.04, 0.12).lerp(day_zenith, sky_day)
	var horizon := Color(0.06, 0.10, 0.25).lerp(day_horizon, sky_day)
	# Forward+ decodes the light colour to linear, which turns the warm evening sun far
	# more orange than the tuned Compatibility look: hand it the sRGB-encoded colour.
	sun.light_color = _fp_color(sun_col)
	# High sun: shadows are short, so a shorter shadow range costs little visually and keeps
	# the shadow pass (many tree casters in the falls / jungle views) within budget.
	sun.directional_shadow_max_distance = lerpf(SHADOW_DISTANCE, 260.0, smoothstep(35.0, 65.0, sun_el))
	sun.light_energy = maxf(day_energy * 1.3 * (FP_SUN if _fplus else 1.0), 0.32 * (1.0 - day))
	var sky_energy := lerpf(0.75, lerpf(1.0, 0.85, warm), sky_day)
	# Afterglow band: from a low sun until ~13 deg below the horizon. Stars once it is dark.
	var twilight := smoothstep(-13.0, -3.0, sun_el) * (1.0 - smoothstep(2.0, 12.0, sun_el))
	var glow_col := Color(1.0, 0.45, 0.18)
	sky_material.set_shader_parameter("glow_dir", glow_dir)
	sky_material.set_shader_parameter("glow_color", glow_col)
	sky_material.set_shader_parameter("twilight", twilight)
	sky_material.set_shader_parameter("stars", 1.0 - smoothstep(-14.0, -7.0, sun_el))
	RenderingServer.global_shader_parameter_set("sunset_glow",
		Vector4(glow_col.r, glow_col.g, glow_col.b, 0.9 * twilight))
	# w: how far the light has gone (the sea darkens with the land, from a low sun on).
	RenderingServer.global_shader_parameter_set("sunset_dir", Vector4(glow_dir.x, 0.0, glow_dir.z, 1.0 - smoothstep(-4.0, 8.0, sun_el)))

	# Below the horizon the sky shows where the faded ocean plane ends: match the fog.
	var fog_col := horizon.lerp(Color(0.62, 0.78, 0.94) * lerpf(0.12, 1.0, day), 0.55)
	var ground := fog_col.lerp(Color(0.10, 0.26, 0.42) * lerpf(0.15, 1.0, day), 0.35)
	sky_material.set_shader_parameter("zenith_color", zenith)
	sky_material.set_shader_parameter("horizon_color", horizon)
	sky_material.set_shader_parameter("ground_color", ground)
	sky_material.set_shader_parameter("sun_color", day_sun)
	sky_material.set_shader_parameter("sky_energy", sky_energy)
	var lit := Color(1.0, 0.97, 0.93).lerp(Color(1.0, 0.80, 0.62), warm)
	var shade := Color(0.66, 0.71, 0.80).lerp(Color(0.58, 0.52, 0.62), warm)
	sky_material.set_shader_parameter("cloud_lit", Color(0.10, 0.12, 0.18).lerp(lit, day))
	sky_material.set_shader_parameter("cloud_shade", Color(0.04, 0.05, 0.08).lerp(shade, day))
	if clouds and clouds.has_method("set_light"):
		clouds.call("set_light", to_sun, day_sun, zenith, horizon, day, warm)

	# Fog matches the horizon haze so distant terrain/water melt into the sky.
	environment.fog_light_color = fog_col
	environment.fog_sun_scatter = 0.25 * day
	# Ambient: the sky radiance alone goes nearly black on the ground right after sunset
	# (the direct sun fades out first), so from a low sun into the night a flat cool
	# twilight / moonlight fill takes over part of it and the ground still reads dimly.
	var dusk := (1.0 - smoothstep(0.0, 10.0, sun_el)) * day   # sun low or just set
	var night_fill := Color(0.20, 0.30, 0.58)
	var dusk_fill := Color(0.52, 0.55, 0.66)
	environment.ambient_light_color = night_fill.lerp(dusk_fill, day)
	environment.ambient_light_sky_contribution = 1.0 - 0.6 * maxf(dusk, 1.0 - day)
	# Forward+ shades in linear space: the same fill reads darker there.
	var fill_gain := 1.6 if _fplus else 1.0
	environment.ambient_light_energy = 0.6 * (lerpf(1.0, FP_AMBIENT, day) if _fplus else 1.0) \
		+ (1.8 * dusk + 0.35 * (1.0 - day)) * fill_gain
	# Slightly longer exposure at night (the eye adapts), so moonlit ground is blue, not black.
	environment.tonemap_exposure = lerpf(1.45, 1.0, day)
	# Low sun: AgX flattens the warm light into beige; add contrast and saturation so
	# golden hour keeps deep greens, blue water and orange light.
	# Fades out as the sun sets: high contrast would crush the dim twilight ground to black.
	var golden := warm * smoothstep(-1.0, 6.0, sun_el)
	environment.tonemap_agx_contrast = lerpf(1.25, 1.42, golden)
	var sat_gain := FP_SATURATION if _fplus else 1.0
	environment.adjustment_saturation = lerpf(1.12, 1.26, golden) * sat_gain
	sky_material.set_shader_parameter("sat_comp", 1.0 / sat_gain)
