// Transparent effects of the Life module.
// mode 0 wake    : UV.x across (0..1), UV.y along (0 at the stern). Scrolling foam.
// mode 1 beam    : light cone (lighthouse / UFO); UV.y along the beam.
// mode 2 rainbow : UV.x across the band (0 outer red .. 1 inner violet), UV.y along the arc.
// mode 3 mist    : whale spout / waterfall spray puff; UV centred disc.
// mode 4 fall    : waterfall sheet, streaks run down (UV.y 0 at the top).
// mode 5 churn   : foam ring of churning water (kraken), UV centred quad.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

uniform int mode = 0;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color = vec4(1.0);
uniform float intensity = 1.0;
uniform float speed = 1.0;

varying vec3 v_world;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 spectrum(float x) {
	// red outside, violet inside
	vec3 c = vec3(1.0 - smoothstep(0.15, 0.45, x), smoothstep(0.1, 0.4, x) * (1.0 - smoothstep(0.55, 0.85, x)),
		smoothstep(0.5, 0.8, x));
	c += vec3(0.35, 0.0, 0.25) * smoothstep(0.85, 1.0, x);
	return c;
}

void fragment() {
	vec2 uv = UV;
	float a = 0.0;
	vec3 col = tint.rgb;
	if (mode == 0) {
		// Wake: two Kelvin arms of breaking foam at the edges, the propeller / hull wash in
		// the middle (dense at the stern, breaking up behind), fading with distance.
		float along = uv.y;
		float across = abs(uv.x - 0.5) * 2.0;
		float n = texture(noise_tex, vec2(uv.x * 1.5, uv.y * 4.0 - TIME * 0.35 * speed)).r;
		float n2 = texture(noise_tex, vec2(uv.x * 4.0 + 0.3, uv.y * 9.0 - TIME * 0.6 * speed)).g;
		float n3 = texture(noise_tex, vec2(uv.x * 7.0 + 0.7, uv.y * 16.0 - TIME * 0.9 * speed)).b;
		float arm = smoothstep(0.62, 0.9, across) * (1.0 - smoothstep(0.9, 1.0, across));
		float arm_foam = arm * smoothstep(0.3, 0.6, n * 0.7 + n3 * 0.5);
		float core_w = mix(0.18, 0.45, along);
		float core = (1.0 - smoothstep(core_w * 0.5, core_w, across)) * (1.0 - smoothstep(0.0, 0.75, along));
		float core_foam = core * smoothstep(0.25, 0.55, n2 * 0.7 + n3 * 0.45 + (1.0 - along) * 0.25);
		float sheen = (1.0 - smoothstep(0.0, 1.0, across)) * 0.12 * (1.0 - along);
		a = (max(arm_foam * 0.9, core_foam) + sheen) * pow(1.0 - along, 1.2) * intensity;
		col = mix(vec3(0.75, 0.88, 0.92), vec3(1.0), smoothstep(0.2, 0.6, max(arm_foam, core_foam)));
	} else if (mode == 1) {
		float fres = abs(dot(normalize(NORMAL), normalize(VIEW)));
		a = intensity * pow(fres, 2.0) * (1.0 - uv.y) * (1.0 - uv.y) * tint.a;
	} else if (mode == 2) {
		col = spectrum(uv.x);
		float band = smoothstep(0.0, 0.12, uv.x) * (1.0 - smoothstep(0.88, 1.0, uv.x));
		a = band * smoothstep(0.0, 0.25, uv.y) * (1.0 - smoothstep(0.75, 1.0, uv.y)) * intensity * 0.55;
	} else if (mode == 3) {
		float r = length(uv - 0.5) * 2.0;
		float n = texture(noise_tex, uv * 0.8 + vec2(TIME * 0.05, -TIME * 0.2)).r;
		a = (1.0 - smoothstep(0.2, 1.0, r + (n - 0.5) * 0.6)) * intensity;
	} else if (mode == 4) {
		float n = texture(noise_tex, vec2(uv.x * 2.0, uv.y * 0.7 - TIME * 1.2 * speed)).r;
		float n2 = texture(noise_tex, vec2(uv.x * 5.0 + 0.4, uv.y * 1.5 - TIME * 1.9 * speed)).g;
		float n3 = texture(noise_tex, vec2(uv.x * 9.0 + 0.2, uv.y * 2.5 - TIME * 2.3 * speed)).b;
		float streak = smoothstep(0.3, 0.8, n * 0.7 + n2 * 0.5);
		// Ragged, foamy edges: the sheet tears into separate ribbons and spray at the sides.
		float ex = min(uv.x, 1.0 - uv.x);
		float edge = smoothstep(0.0, 0.16, ex + (n3 - 0.5) * 0.2 + (n2 - 0.5) * 0.1);
		float tear = smoothstep(0.22, 0.5, n3 * 0.75 + n * 0.35 + ex * 2.2 - uv.y * 0.15);
		float foam = max(streak, 1.0 - smoothstep(0.04, 0.3, ex));
		col = mix(vec3(0.55, 0.75, 0.85), vec3(1.0), foam);
		col = mix(col, vec3(1.0), smoothstep(0.55, 1.0, uv.y) * 0.6);
		a = edge * tear * (0.55 + 0.45 * streak) * intensity;
		a = max(a, edge * smoothstep(0.75, 1.0, uv.y) * 0.5 * intensity * smoothstep(0.3, 0.6, n3));
	}
	if (mode == 5) {
		vec2 q = uv - 0.5;
		float r = length(q) * 2.0;
		float ang = atan(q.y, q.x);
		float n = texture(noise_tex, vec2(ang * 0.8 + TIME * 0.12, r * 1.5 - TIME * 0.3)).r;
		float n2 = texture(noise_tex, vec2(-ang * 1.3 + TIME * 0.07, r * 3.0 + TIME * 0.2)).g;
		float wob = 0.12 * texture(noise_tex, vec2(ang * 0.5, 0.3)).r;
		float ring = smoothstep(0.25, 0.5, r - wob) * (1.0 - smoothstep(0.6, 0.98, r + wob));
		float inner = (1.0 - smoothstep(0.0, 0.45, r)) * 0.55;
		float f = smoothstep(0.35, 0.65, n * 0.7 + n2 * 0.5);
		a = (ring * f + inner * f * 0.8) * intensity;
		col = mix(vec3(0.7, 0.85, 0.9), vec3(1.0), f);
	}
	ALBEDO = col;
	ALPHA = clamp(a, 0.0, 1.0);
}
