// Vertex-coloured static props (buildings, boats, jetty, parked aircraft).
// COLOR.rgb = albedo (sRGB), COLOR.a = roughness (low alpha = glossy glass / paint).
// A little world-space noise breaks up the flat colours.
shader_type spatial;
render_mode cull_back;

uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;

varying vec3 v_world;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 c = COLOR.rgb;
	c = c * c;  // vertex colours are authored in sRGB
	float n = texture(detail_tex, v_world.xz / 3.1 + v_world.y / 5.3).r;
	ALBEDO = c * (0.9 + 0.2 * n);
	ROUGHNESS = clamp(COLOR.a, 0.05, 1.0);
	SPECULAR = mix(0.7, 0.3, COLOR.a);
}
