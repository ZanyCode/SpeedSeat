// Caribbean water: depth-based colour from a baked sea-floor height texture (no depth
// buffer reads, so it behaves the same on gl_compatibility and forward_plus), scrolling
// procedural ripple normals, fresnel/sun specular from the PBR lighting, shoreline
// lapping foam and surf on the reef edge.
shader_type spatial;
render_mode blend_mix, cull_back, depth_draw_opaque, specular_schlick_ggx;

uniform sampler2D floor_tex : filter_linear, repeat_disable;  // R = sea floor height (m)
uniform vec4 floor_rect = vec4(-2880.0, -3360.0, 7680.0, 5760.0);  // x0, z0, size x, size z
uniform sampler2D ripple_tex : filter_linear_mipmap, repeat_enable, hint_normal;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;

uniform vec3 shallow_color : source_color = vec3(0.30, 0.88, 0.80);
uniform vec3 lagoon_color : source_color = vec3(0.05, 0.62, 0.70);
uniform vec3 mid_color : source_color = vec3(0.02, 0.36, 0.56);
uniform vec3 deep_color : source_color = vec3(0.01, 0.13, 0.32);
uniform vec3 foam_color : source_color = vec3(0.95, 0.97, 0.98);
uniform vec2 wind_dir = vec2(-1.0, 0.15);  // trade wind blows towards the west
uniform float ripple_strength = 0.55;
// Sunset afterglow reflected low over the sea (set by environment_builder.gd).
global uniform vec4 sunset_glow;
global uniform vec4 sunset_dir;  // xz = sunset azimuth, w = dusk darkening (0 day .. 1 night)

varying vec3 v_world;

// Constant colours in this shader were tuned on gl_compatibility (no sRGB decoding);
// Forward+ works in linear space, so constants are decoded there.
vec3 tuned(vec3 c) {
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	return pow(max(c, vec3(0.0)), vec3(2.2));
#else
	return c;
#endif
}

// The depth colours were tuned on gl_compatibility, which mixes them as sRGB values.
// Mixed in linear space (Forward+) the lagoon turns pale grey-turquoise, so Forward+
// re-encodes the source_color uniforms (S), mixes like Compatibility and decodes the
// albedo once (to_out).
vec3 S(vec3 c) {
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	return pow(max(c, vec3(0.0)), vec3(1.0 / 2.2));
#else
	return c;
#endif
}

vec3 to_out(vec3 c) {
	return tuned(c);
}

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float sea_floor(vec2 p) {
	vec2 uv = (p - floor_rect.xy) / floor_rect.zw;
	if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) {
		return -80.0;
	}
	return texture(floor_tex, uv).r;
}

// Same, filtered by hand: half-float textures are not linearly filtered everywhere on
// gl_compatibility, and nearest sampling turns the 20 m grid into a staircase shoreline.
// A little noise near the waterline breaks up the straight bilinear contour lines.
float sea_floor_smooth(vec2 p) {
	vec2 uv = (p - floor_rect.xy) / floor_rect.zw;
	if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) {
		return -80.0;
	}
	ivec2 sz = textureSize(floor_tex, 0);
	vec2 t = uv * vec2(sz) - 0.5;
	vec2 f = fract(t);
	ivec2 i0 = clamp(ivec2(floor(t)), ivec2(0), sz - 1);
	ivec2 i1 = min(i0 + 1, sz - 1);
	float a = texelFetch(floor_tex, i0, 0).r;
	float b = texelFetch(floor_tex, ivec2(i1.x, i0.y), 0).r;
	float c = texelFetch(floor_tex, ivec2(i0.x, i1.y), 0).r;
	float d = texelFetch(floor_tex, i1, 0).r;
	f = f * f * (3.0 - 2.0 * f) * 0.35 + f * 0.65;
	float h = mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
	float n = texture(noise_tex, p / 37.0).g * 0.65 + texture(noise_tex, p / 11.0).r * 0.35;
	return h + (n - 0.5) * 0.7 * (1.0 - smoothstep(0.5, 3.0, abs(h)));
}

void fragment() {
	vec2 p = v_world.xz;
	float dist = length(v_world - CAMERA_POSITION_WORLD);
	float floor_h = sea_floor_smooth(p);
	float depth = -floor_h;

	// --- ripples: three scrolling octaves of a procedural normal map.
	vec2 w = normalize(wind_dir);
	float t = TIME;
	vec2 n1 = texture(ripple_tex, p / 47.0 + w * t * 0.010).rg * 2.0 - 1.0;
	vec2 n2 = texture(ripple_tex, p / 17.0 + vec2(-w.y, w.x) * t * 0.017 + 0.37).rg * 2.0 - 1.0;
	vec2 n3 = texture(ripple_tex, p / 5.3 + w * t * 0.045 + 0.71).rg * 2.0 - 1.0;
	float near = 1.0 - smoothstep(150.0, 2500.0, dist);
	vec2 slope = (n1 * 0.9 + n2 * 0.7 * near + n3 * 0.45 * near * near) * ripple_strength;
	// Calmer inside the lagoon.
	slope *= mix(0.55, 1.0, smoothstep(2.0, 12.0, depth));
	vec3 wn = normalize(vec3(slope.x, 1.0, slope.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);

	// --- colour by depth.
	vec3 col = mix(S(shallow_color), S(lagoon_color), smoothstep(0.4, 4.5, depth));
	col = mix(col, S(mid_color), smoothstep(4.5, 16.0, depth));
	col = mix(col, S(deep_color), smoothstep(16.0, 55.0, depth));
	// Lagoon floor seen through the clear water: coral heads and seagrass beds as dark
	// blotches, sand ripples and light caustics, all fading out with depth.
	float vis = (1.0 - smoothstep(1.0, 14.0, depth)) * smoothstep(0.25, 1.2, depth);
	float blot = texture(noise_tex, p / 61.0).g * 0.6 + texture(noise_tex, p / 17.0).r * 0.4;
	float coral = smoothstep(0.58, 0.72, blot);
	col = mix(col, col * vec3(0.45, 0.62, 0.66), coral * vis * 0.85);
	float sand_rip = texture(noise_tex, vec2(p.x * 0.11 + p.y * 0.03, p.y * 0.35) / 9.0).b;
	col *= 1.0 + (sand_rip - 0.5) * 0.18 * vis * (1.0 - coral);
	float ca = texture(noise_tex, p / 6.0 + w * t * 0.05).r + texture(noise_tex, p / 7.3 - w * t * 0.04 + 0.5).g;
	col += vec3(0.10, 0.14, 0.12) * smoothstep(1.15, 1.45, ca) * vis * (1.0 - coral);
	float alpha = 1.0 - exp(-max(depth, 0.0) * 0.55);
	alpha = mix(0.15, 1.0, alpha);

	// --- foam.
	float nz = texture(noise_tex, p / 23.0 + w * t * 0.02).r;
	float nz2 = texture(noise_tex, p / 7.0 - w * t * 0.03).g;
	// Shoreline: lapping bands moving up the beach.
	float shore = 1.0 - smoothstep(0.0, 0.7, depth);
	float lap = sin(depth * 9.0 - t * 1.6 + nz * 6.0) * 0.5 + 0.5;
	float foam = shore * smoothstep(0.55, 0.9, lap) * smoothstep(0.25, 0.6, nz2 + 0.2);
	foam += (1.0 - smoothstep(0.0, 0.12, depth)) * 0.8;
	// Reef surf: shallow crest next to deep water.
	float hn = min(min(sea_floor(p + vec2(0.0, 45.0)), sea_floor(p - vec2(0.0, 45.0))),
			min(sea_floor(p + vec2(45.0, 0.0)), sea_floor(p - vec2(45.0, 0.0))));
	float reef = smoothstep(4.0, 18.0, -hn) * (1.0 - smoothstep(0.6, 3.0, depth));
	float surf = reef * (0.35 + 0.65 * smoothstep(0.45, 0.75, nz + 0.25 * sin(t * 0.9 + p.x * 0.02)));
	surf *= smoothstep(0.2, 0.55, nz2 + 0.25);
	foam = clamp(foam + surf * 1.2, 0.0, 1.0) * step(0.0, depth + 0.05);

	// The bright lagoon albedo would glow under the flat dusk / night fill light (lit from
	// below): darken it with the land as the sun goes, leaving the sky reflection.
	// (Darkened before the decode, so Forward+ darkens as much as Compatibility.)
	ALBEDO = to_out(mix(col, S(foam_color), foam) * mix(1.0, 0.32, sunset_dir.w));
	// Fade the far edge of the plane into the sky's hazy below-horizon colour.
	float hdist = length(v_world.xz - CAMERA_POSITION_WORLD.xz);
	float edge = 1.0 - smoothstep(15000.0, 21500.0, hdist);
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	// Blending in linear space lets much more of the bright sand floor through (pale,
	// greyish lagoon): thicken the water like the sRGB blend of Compatibility.
	alpha = 1.0 - pow(1.0 - alpha, 1.4);
#endif
	ALPHA = clamp(max(alpha, foam), 0.0, 1.0) * edge;
	// Afterglow on the sea: grazing reflection towards the sunset azimuth.
	if (sunset_glow.a > 0.001) {
		vec3 vdir = normalize(v_world - CAMERA_POSITION_WORLD);
		float face = max(dot(normalize(vdir.xz + vec2(1e-5)), normalize(sunset_dir.xz + vec2(1e-5))), 0.0);
		float graze = pow(1.0 - clamp(-vdir.y, 0.0, 1.0), 4.0);
		float gain = 1.0;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
		gain = 0.25;  // Forward+ also reflects the sky's glow band much more strongly
#endif
		EMISSION = gain * tuned(sunset_glow.rgb) * sunset_glow.a * pow(face, 5.0) * (0.15 + 0.85 * graze) * (1.0 - foam);
	}
	ROUGHNESS = mix(0.06, 0.7, foam);
	SPECULAR = 0.5;
	METALLIC = 0.0;
}
