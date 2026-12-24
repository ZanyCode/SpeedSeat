// Airport night glow: lit tower cab, hangar doors and terminal windows (flat panels) and
// the light pools of the apron floodlights (COLOR.a = 1: radial falloff on a ground quad).
// Additive, so it is invisible by day; `lights` (0 day .. 1 night) is set by airport.gd.
// Works the same on gl_compatibility (where the pools stand in for real lights) and
// forward_plus (OmniLights light the apron, the pools only add a little bloom).
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled, skip_vertex_transform;

uniform float lights : hint_range(0.0, 1.0) = 0.0;
uniform float pool_gain = 1.0;

void vertex() {
	vec3 vc = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	// Slightly towards the camera so the panels / pools win over the surfaces they sit on
	// (the paved surface is pulled by 0.12 % of the distance, see paved.gdshader).
	float d = length(vc);
	VERTEX = vc + normalize(-vc) * (0.003 * d + 0.05);
	NORMAL = vec3(0.0, 0.0, 1.0);
}

void fragment() {
	float k = 1.0;
	if (COLOR.a > 0.5) {
		vec2 q = UV * 2.0 - 1.0;
		k = pow(max(1.0 - length(q), 0.0), 1.6) * pool_gain * 0.6;
	}
	vec3 c = COLOR.rgb;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	c = pow(c, vec3(2.2));  // vertex colours are sRGB values; Forward+ shades in linear
#endif
	ALBEDO = c * k * smoothstep(0.15, 0.6, lights);
}
