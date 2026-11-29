// Translucent propeller disc for high rpm: a faint, slightly dark haze (darker towards the hub,
// where the black rear faces dominate), a thin pale line where the painted tips run, faint
// blade ghosts and a slow strobing arc that drift with `phase`. No saturated colours: a real
// disc at 2300 rpm is barely visible. UV = position on the disc in prop radii.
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
	float tip = smoothstep(0.90, 0.92, r) * (1.0 - smoothstep(0.955, 0.98, r));
	// Fine concentric shimmer (blade twist catching the light).
	float rings = 0.5 + 0.5 * sin(r * 140.0 + hash(floor(r * 40.0)) * 6.0);
	// Slow strobing arc (camera shutter vs. blade passing), a broad soft sector.
	float arc = smoothstep(0.55, 1.0, cos(a * 2.0 - phase)) * smoothstep(0.45, 0.8, r);
	vec3 col = mix(vec3(0.06, 0.06, 0.065), vec3(0.30, 0.30, 0.31), smoothstep(0.3, 0.85, r) * 0.6);
	col = mix(col, vec3(0.62, 0.60, 0.55), tip);   // pale, desaturated tip line
	float alpha = chord * (0.035 + 0.02 * rings + 0.05 * ghost + 0.02 * lobe + 0.03 * arc);
	alpha = max(alpha, tip * (0.06 + 0.05 * ghost));
	float edge = 1.0 - smoothstep(0.975, 1.0, r);
	ALBEDO = col;
	ALPHA = clamp(opacity * alpha * edge, 0.0, 1.0);
}
