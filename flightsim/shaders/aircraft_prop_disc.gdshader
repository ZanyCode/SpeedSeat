// Translucent propeller disc for high rpm: motion blur plus faint aliasing blade streaks.
// UV = position on the disc in units of the prop radius.
shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, depth_draw_never, shadows_disabled;

uniform float opacity = 0.0;
uniform float phase = 0.0;

void fragment() {
	vec2 p = UV;
	float r = length(p);
	float a = atan(p.y, p.x);
	float blades = pow(abs(cos(a - phase)), 18.0);
	float tip = smoothstep(0.86, 0.92, r);
	vec3 col = mix(vec3(0.10, 0.10, 0.11), vec3(0.85, 0.85, 0.82), tip);
	float base = 0.10 + 0.05 * tip;
	float edge = (1.0 - smoothstep(0.96, 1.0, r)) * smoothstep(0.17, 0.26, r);
	ALBEDO = col;
	ALPHA = clamp(opacity * (base + 0.16 * blades) * edge, 0.0, 1.0);
}
