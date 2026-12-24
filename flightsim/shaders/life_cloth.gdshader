// Flags and banners of the Life module. Merged world-space mesh, single sided (cull off).
// UV2.x = position along the flag (0 at the pole, 1 at the free end), UV2.y = flag length
// in metres; COLOR.a = phase. The cloth ripples along its normal in the trade wind.
shader_type spatial;
render_mode cull_disabled;

varying float v_shade;

void vertex() {
	float u = UV2.x;
	float len = UV2.y;
	float ph = COLOR.a * 6.2832;
	float t = TIME;
	float w = sin(t * 6.5 - u * 6.0 + ph) * 0.10 + sin(t * 2.1 + ph * 1.3 - u * 2.0) * 0.06;
	VERTEX += NORMAL * w * len * u;
	v_shade = cos(t * 6.5 - u * 6.0 + ph) * u;
}

void fragment() {
	vec3 c = COLOR.rgb;
	ALBEDO = c * c * (0.88 + 0.18 * v_shade);
	ROUGHNESS = 0.85;
	BACKLIGHT = vec3(0.25);
}
