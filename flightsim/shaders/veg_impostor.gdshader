// Vegetation impostors: one camera-facing quad per plant, textured with frames baked from the
// real model (8 azimuths x 3 elevations + top view, albedo with baked sky occlusion + object
// space normals), lit like the near meshes. Quad mesh: 4 corners, UV 0..1 (v = 0 at the top).
// Instance COLOR.r = species index (into the uniform tables), INSTANCE_CUSTOM like veg_near.
// Collapses where the near mesh is drawn (d < near range - fade) and beyond the far range;
// in the fade band it dissolves complementary to the near mesh.
shader_type spatial;
render_mode cull_disabled, world_vertex_coords;

const int MAX_SPECIES = 32;
uniform sampler2D imp_albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D imp_normal : hint_normal, filter_linear_mipmap, repeat_disable;
uniform vec3 cam_pos = vec3(0.0);
uniform float fade = 18.0;
uniform float range_scale = 1.0;      // graphics presets scale near/far ranges
uniform vec4 species_box[MAX_SPECIES];   // centre xyz (model units), half size
uniform vec4 species_rect[MAX_SPECIES];  // sheet origin uv, near range, far range
uniform float species_rock[MAX_SPECIES];  // 1 = rock (keeps its grey albedo), 2 = pale rock base
uniform vec2 sheet_cell = vec2(0.03125, 0.0625);  // one frame in sheet uv
uniform vec3 bloom_color : source_color = vec3(0.824, 0.275, 0.165);  // #d2462a
uniform vec3 haze_color : source_color = vec3(0.30, 0.42, 0.30);
uniform float leaf_saturation = 1.15;
uniform float canopy_grade = 0.7;
uniform float canopy_dark = 0.8;
global uniform sampler2D veg_zone_tex : filter_linear, repeat_disable;
global uniform vec4 veg_zone_rect;

varying float v_fade;
varying vec2 v_uv;
varying vec3 v_ax;
varying vec3 v_az;
varying float v_var;
varying float v_tint;
varying float v_bloom;
varying vec3 v_zone;  // x = rainforest (not dry scrub), y = montane, z = curvature (0.5 flat)
varying float v_dist;
varying float v_rock;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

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

void vertex() {
	int s = int(COLOR.r + 0.5);
	vec4 box = species_box[s];
	vec4 rect = species_rect[s];
	v_rock = species_rock[s];
	vec3 origin = MODEL_MATRIX[3].xyz;
	vec3 ax = MODEL_MATRIX[0].xyz;
	vec3 az = MODEL_MATRIX[2].xyz;
	float scale = length(MODEL_MATRIX[1].xyz);
	ax = normalize(vec3(ax.x, 0.0, ax.z));
	az = normalize(vec3(az.x, 0.0, az.z));
	vec3 centre = origin + (ax * box.x + vec3(0.0, box.y, 0.0) + az * box.z) * scale;
	float d = distance(origin, cam_pos);
	float near_r = rect.z * range_scale;
	v_fade = smoothstep(near_r - fade, near_r, d);  // 0 inside the near range .. 1 beyond
	v_dist = d;
	v_var = INSTANCE_CUSTOM.x;
	v_tint = INSTANCE_CUSTOM.y;
	v_bloom = INSTANCE_CUSTOM.w;
	vec3 zt = texture(veg_zone_tex, (MODEL_MATRIX[3].xz - veg_zone_rect.xy) / veg_zone_rect.zw).rgb;
	v_zone = vec3(1.0 - zt.r, zt.g, zt.b);
	v_ax = ax;
	v_az = az;
	if (d < near_r - fade || d > rect.w * range_scale) {
		VERTEX = vec3(0.0);
		v_uv = vec2(0.0);
	} else {
		vec3 dv = normalize(cam_pos - centre);
		vec3 lv = vec3(dot(dv, ax), dv.y, dot(dv, az));
		float el = degrees(asin(clamp(lv.y, -1.0, 1.0)));
		float azm = degrees(atan(lv.x, lv.z));
		float col = mod(floor(azm / 45.0 + 0.5) + 8.0, 8.0);
		float row = el < 20.0 ? 0.0 : (el < 50.0 ? 1.0 : (el < 77.5 ? 2.0 : 3.0));
		vec3 upref = vec3(0.0, 1.0, 0.0);
		if (row > 2.5) {
			col = 0.0;
			upref = -az;
		}
		vec3 right = normalize(cross(upref, dv));
		vec3 upv = cross(dv, right);
		float h = box.w * scale;
		vec3 p = centre + (right * (UV.x * 2.0 - 1.0) + upv * (1.0 - 2.0 * UV.y)) * h;
		VERTEX = p;
		v_uv = rect.xy + (vec2(col, row) + UV) * sheet_cell;
	}
}

void fragment() {
	if (hash12(floor(FRAGCOORD.xy)) >= v_fade && v_fade < 1.0) {
		discard;
	}
	vec4 a = texture(imp_albedo, v_uv);
	vec3 n = texture(imp_normal, v_uv).xyz * 2.0 - 1.0;
	// Edge mips blend in background texels: never normalise a (near) zero normal.
	n = mix(vec3(0.0, 1.0, 0.0), n, smoothstep(0.2, 0.45, length(n)));
	vec3 col = to_grade_space(a.rgb);
	float l = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(vec3(l), col, leaf_saturation);
	float tt = (v_tint - 0.5) * mix(1.0, 0.3, v_zone.x);
	col *= vec3(1.0 + 0.35 * tt, 1.0 + 0.08 * tt, 1.0 - 0.45 * tt) * (0.85 + 0.3 * v_var);
	// Same grade as veg_near on foliage only (not bark, not the grey rocks).
	float chroma = max(col.r, max(col.g, col.b)) - min(col.r, min(col.g, col.b));
	float leafy = smoothstep(-0.04, 0.03, col.g - col.r) * smoothstep(0.03, 0.10, chroma);
	col = mix(col, rainforest_grade(col, v_zone.x, v_zone.y) * ridge_valley(v_zone.z), leafy);
	// Pale, grey leaf undersides baked into the sheet read as white specks from above (critic
	// round 15): fold them into a shaded leaf tone. Rocks keep their grey.
	float pale = step(v_rock, 0.5) * (1.0 - leafy) * smoothstep(0.28, 0.5, l)
		* (1.0 - smoothstep(0.05, 0.12, chroma));
	col = mix(col, rainforest_grade(vec3(0.18, 0.25, 0.10), v_zone.x, v_zone.y) * (0.7 + 0.6 * l), pale);
	// The tree baked on a pale rock slab: darken the slab to mossy basalt.
	float slab = step(1.5, v_rock) * (1.0 - leafy) * smoothstep(0.2, 0.4, l);
	col = mix(col, vec3(0.13, 0.14, 0.11) * (0.7 + 0.8 * l), slab);
	if (v_bloom > 0.5 && v_var < 0.5) {  // half of the flagged crowns: rare accents
		float g = smoothstep(0.02, 0.12, col.g - col.r);  // foliage, not bark
		// Patchy clusters with green between them, shaded by the impostor's own texture.
		float nb = hash12(floor(v_uv * 160.0));
		vec3 fl = to_grade_space(bloom_color) * clamp(l / 0.28, 0.35, 1.4);
		col = mix(col, fl, g * step(0.45, nb) * 0.75);
	}
	// far forests melt into one canopy tone
	col = mix(col, to_grade_space(haze_color) * (0.6 + 0.8 * l), smoothstep(1800.0, 5000.0, v_dist) * 0.5);
	vec3 wn = normalize(v_ax * n.x + vec3(0.0, n.y, 0.0) + v_az * n.z);
	ALBEDO = from_grade_space(col);
	vec2 tdx = dFdx(v_uv) * vec2(textureSize(imp_albedo, 0));
	vec2 tdy = dFdy(v_uv) * vec2(textureSize(imp_albedo, 0));
	float mip = max(0.0, 0.5 * log2(max(dot(tdx, tdx), dot(tdy, tdy))));
	ALPHA = a.a * (1.0 + 0.3 * mip);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = 0.8;
	SPECULAR = 0.3;
	BACKLIGHT = from_grade_space(vec3(0.2, 0.25, 0.1));
}
