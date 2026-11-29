// Life module static props (easter eggs, beach furniture, boats). Vertex-coloured like
// world_props.gdshader: COLOR.rgb = albedo (sRGB), COLOR.a = roughness.
// UV2.x selects a material kind: 0 plain, 1 lamp (glows with `lights`), 2 always glowing,
// 3 gold (metallic sparkle), 4 water (glossy, shimmering).
shader_type spatial;
render_mode cull_back;

uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;
uniform float lights = 0.0;  // 0 = day, 1 = night (set by life.gd from the hour)

varying vec3 v_world;
varying vec2 v_mark;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_mark = UV2;
}

void fragment() {
	vec3 c = COLOR.rgb;
	c = c * c;
	float n = texture(detail_tex, v_world.xz / 3.1 + v_world.y / 5.3).r;
	int kind = int(v_mark.x + 0.5);
	ALBEDO = c * (0.9 + 0.2 * n);
	ROUGHNESS = clamp(COLOR.a, 0.05, 1.0);
	SPECULAR = mix(0.7, 0.3, COLOR.a);
	if (kind == 1) {
		EMISSION = c * lights * 5.0;
	} else if (kind == 2) {
		EMISSION = c * 2.5;
	} else if (kind == 3) {
		METALLIC = 0.85;
		ROUGHNESS = 0.22;
		float sp = sin(TIME * 2.7 + v_world.x * 3.1 + v_world.z * 2.3) * sin(TIME * 1.9 - v_world.y * 4.7);
		EMISSION = c * (0.25 + 1.6 * smoothstep(0.75, 0.98, sp));
	} else if (kind == 4) {
		vec2 p = v_world.xz + v_world.y * 0.7;
		float r = texture(detail_tex, p / 9.0 + vec2(0.0, TIME * 0.35)).r;
		ALBEDO = c * (0.75 + 0.5 * r);
		ROUGHNESS = 0.06;
		SPECULAR = 0.6;
		EMISSION = c * 0.15 * r;
	}
}
