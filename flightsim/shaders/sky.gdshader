// Tropical sky: gradient + sun disk/glow + a procedural cumulus layer projected onto a
// plane (perspective-correct towards the horizon). No TIME use, so the radiance map is
// only rebuilt when parameters change. Works on gl_compatibility and forward_plus.
shader_type sky;

uniform vec3 zenith_color : source_color = vec3(0.13, 0.34, 0.72);
uniform vec3 horizon_color : source_color = vec3(0.62, 0.76, 0.88);
uniform vec3 ground_color : source_color = vec3(0.20, 0.36, 0.48);
uniform vec3 sun_color : source_color = vec3(1.0, 0.85, 0.62);
uniform float sun_disk_scale = 1.0;
uniform float sky_energy = 1.0;
uniform vec3 cloud_lit : source_color = vec3(1.0, 0.95, 0.88);
uniform vec3 cloud_shade : source_color = vec3(0.55, 0.60, 0.70);
uniform float cloud_coverage = 0.33;
uniform float cloud_scale = 1.6;
uniform vec2 cloud_offset = vec2(0.0, 0.0);
// Sunset / afterglow band on the horizon around the real sun azimuth (the light follows
// the moon at night, so the sun direction comes in separately), and stars at night.
uniform vec3 glow_dir = vec3(-1.0, 0.0, 0.0);
uniform vec3 glow_color : source_color = vec3(1.0, 0.45, 0.18);
uniform float twilight = 0.0;
uniform float stars = 0.0;
// Forward+ gets a global saturation boost for the lit ground (environment_builder.gd);
// the sky is desaturated by the same factor beforehand so it keeps the tuned colour.
uniform float sat_comp = 1.0;

float hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	vec2 u = f * f * (3.0 - 2.0 * f);
	float a = hash(i);
	float b = hash(i + vec2(1.0, 0.0));
	float c = hash(i + vec2(0.0, 1.0));
	float d = hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
	float s = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 5; i++) {
		s += a * vnoise(p);
		p = rot * p * 2.03 + vec2(17.1, 9.3);
		a *= 0.5;
	}
	return s;
}

vec2 hash2(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.xx + p3.yz) * p3.zy);
}

// Inverted cellular noise: round puffs centred on random feature points.
float puffs(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	float best = 1.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 g = vec2(float(x), float(y));
			vec2 o = hash2(i + g);
			vec2 r = g + o - f;
			// Random puff size per cell.
			float size = 0.55 + 0.45 * hash(i + g + 7.0);
			best = min(best, dot(r, r) / (size * size));
		}
	}
	return 1.0 - sqrt(best);
}

// Cumulus density: clusters of puffs (two scales), eroded by fbm detail and thinned out
// by a large-scale coverage field so the sky has open blue gaps.
float cloud_density(vec2 p) {
	float field = vnoise(p * 0.11 + 5.0) * 0.7 + vnoise(p * 0.27) * 0.3;
	float shape = puffs(p * 0.55) * 0.65 + puffs(p * 1.3 + 3.1) * 0.35;
	float detail = fbm(p * 2.2);
	float dens = shape * 0.85 + detail * 0.32 + (field - 0.5) * 1.1;
	return smoothstep(1.0 - cloud_coverage, 1.0 - cloud_coverage + 0.22, dens);
}

// The whole sky was tuned on gl_compatibility, which mixes and adds these colours as sRGB
// values. Forward+ decodes source_color uniforms to linear, and gradients / glows mixed in
// linear space come out pale lavender-grey (the bright warm horizon dominates the blend).
// So Forward+ re-encodes the uniforms (S), does exactly the Compatibility maths in sRGB
// space, and decodes the result once at the end (to_out). Constants are used as they are.
vec3 S(vec3 c) {
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	return pow(max(c, vec3(0.0)), vec3(1.0 / 2.2));
#else
	return c;
#endif
}

vec3 to_out(vec3 c) {
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	return pow(max(c, vec3(0.0)), vec3(2.2));
#else
	return c;
#endif
}

vec3 tuned(vec3 c) {
	return c;
}

void sky() {
	vec3 d = normalize(EYEDIR);
	float y = d.y;
	vec3 sun_dir = LIGHT0_DIRECTION;
	float sun_up = clamp(sun_dir.y * 3.0 + 0.2, 0.0, 1.0);
	float mu = dot(d, sun_dir);

	// Sky gradient.
	float t = pow(1.0 - clamp(y, 0.0, 1.0), 3.5);
	vec3 col = mix(S(zenith_color), S(horizon_color), t);
	// Warm glow around the sun, stronger near the horizon.
	float glow = pow(max(mu, 0.0), 6.0) * (0.25 + 0.6 * t) + pow(max(mu, 0.0), 48.0) * 0.6;
	col += S(sun_color) * glow * 0.55 * sun_up;
	// Afterglow: orange low on the western horizon, pink above it, a faint purple belt
	// opposite. Strongest around the sun azimuth.
	if (twilight > 0.001) {
		vec2 hd = normalize(d.xz + vec2(1e-5));
		vec2 sd = normalize(glow_dir.xz + vec2(1e-5));
		float face = 0.5 + 0.5 * dot(hd, sd);
		float yy = max(y, 0.0);
		float band = exp(-yy * 9.0) * pow(face, 3.0);
		vec3 gc = mix(S(glow_color), tuned(vec3(0.95, 0.48, 0.58)), smoothstep(0.02, 0.22, yy));
		float gain = 1.6;
		col += gc * band * twilight * gain;
		col += tuned(vec3(0.30, 0.20, 0.42)) * exp(-yy * 6.0) * pow(1.0 - face, 2.0) * twilight * 0.35;
	}
	// Stars (screen only: they would only add noise to the ambient / reflection map).
	if (stars > 0.001 && !AT_CUBEMAP_PASS && y > 0.0) {
		vec3 sp = d * 160.0;
		vec3 cell = floor(sp);
		float h = hash(cell.xy + cell.z * 17.31);
		if (h > 0.972) {
			vec3 o = vec3(hash(cell.yz + 3.1), hash(cell.zx + 5.7), hash(cell.xy + 9.3)) * 0.6 + 0.2;
			float r = length(fract(sp) - o);
			float b = pow((h - 0.972) / 0.028, 2.0);
			float st = smoothstep(0.16, 0.0, r) * (0.25 + 1.6 * b);
			vec3 tint = tuned(mix(vec3(0.75, 0.85, 1.0), vec3(1.0, 0.9, 0.75), hash(cell.xz + 1.7)));
			col += tint * st * stars * smoothstep(0.02, 0.25, y) / max(sky_energy, 0.3);
		}
	}
	// Below the horizon: hazy ocean colour (fog hides the water plane edge).
	col = mix(col, S(ground_color), smoothstep(0.0, -0.08, y));

	// Clouds.
	if (y > 0.0) {
		vec2 uv = d.xz / (y + 0.08) * cloud_scale + cloud_offset;
		float dens = cloud_density(uv);
		if (dens > 0.001) {
			vec2 to_sun = normalize(sun_dir.xz + vec2(1e-4)) * 0.25;
			float d2 = cloud_density(uv + to_sun);
			// Self-shadowing: denser towards the sun = darker; thin edges glow. Thick cores get
			// a cool grey base, sunlit rims go brighter than white (picked up by the glow), so
			// the cumulus read as lit volumes rather than flat cotton.
			float d3 = cloud_density(uv + to_sun * 2.2);
			float lit = clamp(1.3 - d2 * 0.6 - d3 * 0.35 + (1.0 - dens) * 0.45, 0.0, 1.0);
			float core = smoothstep(0.55, 1.0, dens) * smoothstep(0.4, 0.95, d2);
			vec3 ccol = mix(S(cloud_shade) * 0.95, S(cloud_lit) * (1.0 + 0.35 * LIGHT0_ENERGY * 0.25), lit);
			ccol = mix(ccol, S(cloud_shade) * 0.85, core * 0.3);
			ccol *= 1.0 + 0.25 * pow(lit, 3.0);
			// Silver lining when looking towards the sun.
			ccol += S(sun_color) * pow(max(mu, 0.0), 12.0) * (1.0 - dens) * 1.2;
			ccol *= mix(0.55, 1.0, sun_up);
			// Fade into the horizon haze.
			float fade = smoothstep(0.015, 0.16, y);
			ccol = mix(S(horizon_color), ccol, smoothstep(0.0, 0.25, y) * 0.6 + 0.4);
			col = mix(col, ccol, dens * fade * 0.95);
		}
	}

	// Sun disk (screen only; the directional light already provides the specular).
	if (!AT_CUBEMAP_PASS) {
		float disk = smoothstep(0.99985 - 0.00008 * sun_disk_scale, 0.99993, mu);
		col += S(sun_color) * disk * 25.0 * sun_up;
	}
	float luma = dot(col, vec3(0.299, 0.587, 0.114));
	col = mix(vec3(luma), col, sat_comp);
	COLOR = to_out(col * sky_energy);
}
