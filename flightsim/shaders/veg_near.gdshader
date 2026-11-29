// Near-LOD vegetation (MultiMesh): baked real plant meshes (Poly Haven trees with leaf-cluster
// cards, procedural palms / banana / tree fern). One shared 8x8 tile atlas:
//   UV  = tile-local coordinates (may repeat for bark), UV2.x = atlas tile, UV2.y = sway weight,
//   COLOR.r = baked shade (canopy depth), COLOR.g = 1 on foliage.
// INSTANCE_CUSTOM: x = colour variation, y = tint axis, z = wind phase, w = bloom (flamboyant).
// Instances farther than near_range collapse; across the last `fade` metres they dissolve
// (screen-door) while the impostor (veg_impostor.gdshader) dissolves in.
shader_type spatial;
render_mode cull_disabled, world_vertex_coords;

uniform sampler2D atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 cam_pos = vec3(0.0);
uniform float near_range = 160.0;
uniform float fade = 18.0;
uniform vec2 wind_dir = vec2(-1.0, 0.12);
uniform float wind_strength = 1.0;
uniform float atlas_grid = 8.0;
uniform vec3 bloom_color : source_color = vec3(0.824, 0.275, 0.165);  // #d2462a
uniform float leaf_saturation = 1.15;
uniform float leaf_brightness = 1.0;
uniform float canopy_grade = 0.7;
uniform float canopy_dark = 0.8;
global uniform sampler2D veg_zone_tex : filter_linear, repeat_disable;
global uniform vec4 veg_zone_rect;

varying float v_var;
varying float v_tint;
varying float v_bloom;
varying float v_leaf;
varying float v_shade;
varying float v_tile;
varying float v_fade;
varying vec3 v_wnormal;
varying vec3 v_world;
varying vec3 v_zone;  // x = rainforest (not dry scrub), y = montane, z = curvature (0.5 flat)

// Rainforest / cloud-forest grade (outside the dry leeward scrub): deep, saturated blue-greens
// (hue ~110°) instead of the photo leaves' yellow-olive, slightly darker crowns. `rain` comes
// from the zone map Island publishes (veg_zone_tex R = dry scrub, G = montane).
// Valleys and ravine beds darker, ridges a little lighter, so the relief reads under the canopy.
float ridge_valley(float curv) {
	float k = curv * 2.0 - 1.0;
	// sqrt: moderate gullies already read from the 1-3 km hero views.
	// Valleys a little darker (dense, shaded beds), not a black void.
	return 1.0 - 0.28 * sqrt(max(k, 0.0)) + 0.2 * sqrt(max(-k, 0.0));
}

// The colour grading below was tuned on gl_compatibility, which hands sRGB texture /
// uniform values straight through. Forward+ decodes source_color inputs to linear and
// encodes the output, so there the grading runs on re-encoded values and the result is
// decoded again: both renderers then get the same albedo.
vec3 to_grade_space(vec3 c) {
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	return pow(max(c, vec3(0.0)), vec3(1.0 / 2.2));
#else
	return c;
#endif
}

vec3 from_grade_space(vec3 c) {
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	return pow(max(c, vec3(0.0)), vec3(2.2));
#else
	return c;
#endif
}

vec3 rainforest_grade(vec3 col, float rain, float montane) {
	float l = dot(col, vec3(0.299, 0.587, 0.114));
	vec3 deep = l * mix(vec3(0.48, 1.28, 0.42), vec3(0.46, 1.20, 0.60), montane);
	col = mix(col, deep, canopy_grade * rain);
	return col * mix(1.0, canopy_dark, rain);
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	v_var = INSTANCE_CUSTOM.x;
	v_tint = INSTANCE_CUSTOM.y;
	v_bloom = INSTANCE_CUSTOM.w;
	v_leaf = COLOR.g;
	v_shade = COLOR.r;
	v_tile = UV2.x;
	vec3 zt = texture(veg_zone_tex, (origin.xz - veg_zone_rect.xy) / veg_zone_rect.zw).rgb;
	v_zone = vec3(1.0 - zt.r, zt.g, zt.b);
	float d = distance(origin, cam_pos);
	v_fade = smoothstep(near_range - fade, near_range, d);
	if (d > near_range) {
		VERTEX = origin;
	} else {
		float scale = length(MODEL_MATRIX[1].xyz);
		float ph = INSTANCE_CUSTOM.z * 6.2831;
		float h = UV2.y;
		vec3 wd = normalize(vec3(wind_dir.x, 0.0, wind_dir.y));
		float gust = 0.6 + 0.4 * sin(TIME * 0.35 + origin.x * 0.004 + origin.z * 0.003);
		float sway = (0.6 + 0.4 * sin(TIME * 0.9 + ph)) * gust * wind_strength;
		VERTEX += wd * sway * 0.045 * h * h * scale * 4.0;
		// leaf flutter
		float fl = v_leaf * h;
		VERTEX += vec3(sin(TIME * 3.1 + ph + VERTEX.x * 0.8), sin(TIME * 2.7 + ph + VERTEX.z * 0.9) * 0.6,
				cos(TIME * 3.4 + ph + VERTEX.y * 0.7)) * 0.035 * fl * scale * gust * wind_strength;
	}
	v_wnormal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_world = VERTEX;
}

void fragment() {
	// Dissolve against the impostor in the hand-over band.
	if (v_fade > 0.0 && hash12(floor(FRAGCOORD.xy)) < v_fade) {
		discard;
	}
	float t = floor(v_tile + 0.5);
	vec2 cell = vec2(mod(t, atlas_grid), floor(t / atlas_grid));
	vec2 luv = fract(UV);
	luv = clamp(luv, vec2(0.004), vec2(0.996));
	vec2 auv = (cell + luv) / atlas_grid;
	// Clamp the gradients so the lowest mips (which mix neighbouring tiles) are never used.
	vec2 gx = dFdx(UV) / atlas_grid;
	vec2 gy = dFdy(UV) / atlas_grid;
	float gl = max(length(gx), length(gy)) * 4096.0;
	float lim = 24.0;
	if (gl > lim) {
		gx *= lim / gl;
		gy *= lim / gl;
	}
	vec4 tex = textureGrad(atlas, auv, gx, gy);
	vec3 col = to_grade_space(tex.rgb);
	if (v_leaf > 0.5) {
		// Per-plant variation: lusher / yellower / bluer crowns.
		float l = dot(col, vec3(0.299, 0.587, 0.114));
		col = mix(vec3(l), col, leaf_saturation);
		// Rainforest crowns vary in lushness, not towards yellow (the scrub keeps its olive).
		float tt = (v_tint - 0.5) * mix(1.0, 0.3, v_zone.x);
		col *= vec3(1.0 + 0.35 * tt, 1.0 + 0.08 * tt, 1.0 - 0.45 * tt) * (0.85 + 0.3 * v_var);
		col = rainforest_grade(col, v_zone.x, v_zone.y) * ridge_valley(v_zone.z);
		if (v_bloom > 0.5 && v_var < 0.5) {  // half of the flagged crowns: rare accents
			// Flamboyant: flower clusters over part of the crown with green showing through;
			// the leaf-card texture keeps modulating the colour so it never reads as paint.
			float n = 0.6 * hash12(floor(v_world.xz * 3.0 + v_world.y * 2.0))
				+ 0.4 * hash12(floor(v_world.xz * 0.7 + v_world.y * 0.5) + 17.0);
			vec3 fl = to_grade_space(bloom_color) * clamp(l / 0.28, 0.35, 1.4);
			col = mix(col, fl, smoothstep(0.45, 0.6, n) * 0.8);
		}
		col *= leaf_brightness;
	}
	ALBEDO = from_grade_space(col * (0.35 + 0.65 * v_shade));
	// Keep foliage coverage in the smaller mips (alpha averages down otherwise).
	vec2 tdx = dFdx(UV) * 512.0;
	vec2 tdy = dFdy(UV) * 512.0;
	float mip = max(0.0, 0.5 * log2(max(dot(tdx, tdx), dot(tdy, tdy))));
	ALPHA = tex.a * (1.0 + 0.28 * mip);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	// Two-sided foliage keeps its rounded crown normal on both faces.
	NORMAL = normalize((VIEW_MATRIX * vec4(v_wnormal, 0.0)).xyz);
	ROUGHNESS = v_leaf > 0.5 ? 0.75 : 0.9;
	SPECULAR = v_leaf > 0.5 ? 0.35 : 0.2;
	BACKLIGHT = from_grade_space(vec3(0.35, 0.45, 0.15)) * v_leaf;
}
