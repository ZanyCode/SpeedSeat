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
uniform vec2 sheet_cell = vec2(0.03125, 0.0625);  // one frame in sheet uv
uniform vec3 bloom_color : source_color = vec3(0.95, 0.22, 0.06);
uniform vec3 haze_color : source_color = vec3(0.30, 0.42, 0.30);
uniform float leaf_saturation = 1.15;

varying float v_fade;
varying vec2 v_uv;
varying vec3 v_ax;
varying vec3 v_az;
varying float v_var;
varying float v_tint;
varying float v_bloom;
varying float v_dist;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void vertex() {
	int s = int(COLOR.r + 0.5);
	vec4 box = species_box[s];
	vec4 rect = species_rect[s];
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
	vec3 col = a.rgb;
	float l = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(vec3(l), col, leaf_saturation);
	float tt = v_tint - 0.5;
	col *= vec3(1.0 + 0.35 * tt, 1.0 + 0.08 * tt, 1.0 - 0.45 * tt) * (0.85 + 0.3 * v_var);
	if (v_bloom > 0.5) {
		float g = smoothstep(0.02, 0.12, col.g - col.r);  // foliage, not bark
		col = mix(col, bloom_color * (0.6 + l), 0.75 * g);
	}
	// far forests melt into one canopy tone
	col = mix(col, haze_color * (0.6 + 0.8 * l), smoothstep(1800.0, 5000.0, v_dist) * 0.5);
	vec3 wn = normalize(v_ax * n.x + vec3(0.0, n.y, 0.0) + v_az * n.z);
	ALBEDO = col;
	vec2 tdx = dFdx(v_uv) * vec2(textureSize(imp_albedo, 0));
	vec2 tdy = dFdy(v_uv) * vec2(textureSize(imp_albedo, 0));
	float mip = max(0.0, 0.5 * log2(max(dot(tdx, tdx), dot(tdy, tdy))));
	ALPHA = a.a * (1.0 + 0.3 * mip);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = 0.8;
	SPECULAR = 0.3;
	BACKLIGHT = vec3(0.2, 0.25, 0.1);
}
