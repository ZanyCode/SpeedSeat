// Translucent propeller disc for high rpm: motion-blurred blades (darker towards the hub,
// where the black rear faces dominate), a painted-tip ring, faint aliasing blade ghosts that
// drift with `phase`, and a soft radial shimmer. UV = position on the disc in prop radii.
shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix, depth_draw_never, shadows_disabled;

uniform float opacity = 0.0;
uniform float phase = 0.0;

float hash(float n) {
	return fract(sin(n * 91.3458) * 47453.5453);
}

void fragment() {
	vec2 p = UV;
	float r = length(p);
	float a = atan(p.y, p.x);
	// Two blades: ghost streaks (sharp) plus a broad blur lobe.
	float ghost = pow(abs(cos(a - phase)), 26.0);
	float lobe = pow(abs(cos(a - phase * 0.5 + 0.6)), 3.0);
	// Blade chord / thickness profile along the radius.
	float chord = smoothstep(0.18, 0.32, r) * (1.0 - smoothstep(0.86, 0.99, r));
	float tip = smoothstep(0.885, 0.905, r) * (1.0 - smoothstep(0.955, 0.985, r));
	float red = smoothstep(0.86, 0.875, r) * (1.0 - smoothstep(0.885, 0.9, r));
	// Fine concentric shimmer (blade twist catching the light).
	float rings = 0.5 + 0.5 * sin(r * 140.0 + hash(floor(r * 40.0)) * 6.0);
	vec3 col = mix(vec3(0.07, 0.07, 0.08), vec3(0.42, 0.43, 0.45), smoothstep(0.3, 0.85, r) * 0.6);
	col = mix(col, vec3(0.95, 0.78, 0.12), tip);
	col = mix(col, vec3(0.75, 0.12, 0.1), red);
	float alpha = chord * (0.09 + 0.05 * rings + 0.10 * ghost + 0.04 * lobe);
	alpha = max(alpha, tip * (0.14 + 0.22 * ghost));
	alpha = max(alpha, red * (0.1 + 0.15 * ghost));
	float edge = 1.0 - smoothstep(0.975, 1.0, r);
	ALBEDO = col;
	ALPHA = clamp(opacity * alpha * edge, 0.0, 1.0);
}
