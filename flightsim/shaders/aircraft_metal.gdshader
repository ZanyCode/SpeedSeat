// Exterior metal and rubber parts (prop blades, gear, exhaust, tyres, hubs): vertex colour
// albedo; COLOR.a selects the finish: 1 = metal (metallic, slightly brushed), 0 = rubber /
// matte black, values in between = painted (dielectric, semi-gloss). Fine wear from
// paint_detail.png sampled tri-planar in rest model space (UV = (z, y), UV2.y = x).
shader_type spatial;
render_mode specular_schlick_ggx;

uniform sampler2D detail : filter_linear_mipmap, repeat_enable;

varying vec3 rest_pos;
varying vec3 model_n;

void vertex() {
	rest_pos = vec3(UV2.y, UV.y, UV.x);
	model_n = NORMAL;
}

void fragment() {
	vec3 n = abs(normalize(model_n));
	n = pow(n, vec3(4.0));
	n /= n.x + n.y + n.z;
	vec4 d = texture(detail, rest_pos.zy * 3.0) * n.x + texture(detail, rest_pos.xz * 3.0) * n.y
		+ texture(detail, rest_pos.xy * 3.0) * n.z;
	float kind = COLOR.a;
	vec3 col = COLOR.rgb;
	if (kind > 0.75) {
		METALLIC = 0.8;
		ROUGHNESS = 0.28 + 0.25 * d.r + 0.2 * d.a;
		col *= 0.9 + 0.15 * d.r;
		SPECULAR = 0.5;
	} else if (kind > 0.25) {
		METALLIC = 0.0;
		ROUGHNESS = 0.4 + 0.2 * d.r;
		col *= 0.92 + 0.1 * d.r;
		SPECULAR = 0.45;
	} else {
		METALLIC = 0.0;
		ROUGHNESS = 0.85 - 0.1 * d.b;
		col *= 0.85 + 0.3 * d.b;
		SPECULAR = 0.25;
	}
	ALBEDO = col;
}
