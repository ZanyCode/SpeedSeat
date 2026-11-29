// Smoke and steam puffs (volcano fumaroles, campfires, BBQ) in ONE MultiMesh of
// camera-facing quads. Instance origin = emitter; INSTANCE_CUSTOM = (rise height m,
// puff size m, cycles per second, phase). Each puff rises, grows, drifts downwind, fades.
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(0.92, 0.92, 0.90);
uniform vec3 shade : source_color = vec3(0.55, 0.57, 0.62);
uniform float opacity = 0.45;
uniform vec2 wind = vec2(-1.0, 0.12);

varying float v_alpha;
varying vec2 v_uv;
varying float v_seed;

void vertex() {
	vec4 cu = INSTANCE_CUSTOM;
	float t = fract(TIME * cu.z + cu.w);
	float h = cu.x;
	vec3 drift = vec3(normalize(wind).x, 0.0, normalize(wind).y);
	float jx = sin(cu.w * 91.7) * 0.5;
	float jz = cos(cu.w * 57.3) * 0.5;
	vec3 centre = vec3(jx * cu.y * 0.4, t * h, jz * cu.y * 0.4) + drift * t * t * h * 0.7;
	float size = cu.y * (0.35 + t * 1.3);
	vec3 right = INV_VIEW_MATRIX[0].xyz;
	vec3 up = INV_VIEW_MATRIX[1].xyz;
	VERTEX = centre + (right * VERTEX.x + up * VERTEX.y) * size;
	v_alpha = smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.45, 1.0, t));
	v_uv = UV;
	v_seed = cu.w;
}

void fragment() {
	vec2 q = v_uv - 0.5;
	float r = length(q) * 2.0;
	float n = texture(noise_tex, v_uv * 0.6 + vec2(v_seed * 3.1, TIME * 0.02)).r;
	float a = (1.0 - smoothstep(0.35, 1.0, r + (n - 0.5) * 0.5)) * v_alpha * opacity;
	ALBEDO = mix(shade, tint, clamp(0.5 - q.y + n * 0.5, 0.0, 1.0));
	ALPHA = a;
}
