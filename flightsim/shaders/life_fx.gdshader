// Transparent effects of the Life module.
// mode 0 wake    : UV.x across (0..1), UV.y along (0 at the stern). Scrolling foam.
// mode 1 beam    : light cone (lighthouse / UFO); UV.y along the beam.
// mode 2 rainbow : UV.x across the band (0 outer red .. 1 inner violet), UV.y along the arc.
// mode 3 mist    : whale spout / waterfall spray puff; UV centred disc.
// mode 4 fall    : waterfall sheet, streaks run down (UV.y 0 at the top).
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
		float along = uv.y;
		float across = abs(uv.x - 0.5) * 2.0;
		float n = texture(noise_tex, vec2(uv.x * 1.5, uv.y * 4.0 - TIME * 0.35 * speed)).r;
		float n2 = texture(noise_tex, vec2(uv.x * 4.0 + 0.3, uv.y * 9.0 - TIME * 0.6 * speed)).g;
		float edge = smoothstep(0.35, 0.95, across) * (1.0 - smoothstep(0.95, 1.0, across));
		float core = (1.0 - smoothstep(0.0, 0.35, across)) * (1.0 - smoothstep(0.0, 0.35, along));
		float foam = max(edge, core) * smoothstep(0.35, 0.65, n * 0.6 + n2 * 0.6);
		a = foam * pow(1.0 - along, 1.4) * intensity;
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
		float streak = smoothstep(0.3, 0.8, n * 0.7 + n2 * 0.5);
		float sides = smoothstep(0.0, 0.15, uv.x) * (1.0 - smoothstep(0.85, 1.0, uv.x));
		col = mix(vec3(0.55, 0.75, 0.85), vec3(1.0), streak);
		a = sides * (0.55 + 0.45 * streak) * intensity;
	}
	ALBEDO = col;
	ALPHA = clamp(a, 0.0, 1.0);
}
