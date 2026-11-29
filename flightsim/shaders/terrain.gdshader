// Island terrain: CC0 photo textures (Poly Haven, Texture2DArray layers, normalised to a
// neutral mean and tinted here so the art direction stays in one place) blended by the
// vertex material weights and the vegetation zone map shared with vegetation.gd:
//   COLOR = (sand, forest, rock, macro variation)   UV = (dry leeward, montane)
//   UV2   = (mangrove, cultivated)
// Anti-tiling: every layer is sampled at two scales/rotations blended by a world noise, with
// macro brightness/hue variation on top; dirt roads come from a segment list.
// World-space normal mapping (no tangents needed). Works on gl_compatibility and forward_plus.
shader_type spatial;
render_mode cull_back;

uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2DArray albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2DArray normal_tex : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float tex_detail_range = 2200.0;   // beyond: tints only (cheaper, no shimmering)
uniform float normal_strength = 0.5;
uniform float normal_range = 400.0;        // normal-map taps only closer than this (0 = off)
uniform vec2 crater_center = vec2(450.0, -1150.0);  // Island.PEAKS[0] (sulphur / ash round the vents)

// Layer order: 0 sand, 1 wet sand, 2 grass, 3 dry grass, 4 forest floor, 5 mossy rock,
// 6 volcanic rock, 7 laterite dirt, 8 mangrove mud, 9 meadow.
uniform vec3 c_sand : source_color = vec3(0.95, 0.88, 0.72);
uniform vec3 c_wet : source_color = vec3(0.66, 0.58, 0.45);
uniform vec3 c_grass : source_color = vec3(0.25, 0.30, 0.12);
uniform vec3 c_dry : source_color = vec3(0.56, 0.50, 0.29);
uniform vec3 c_forest : source_color = vec3(0.13, 0.15, 0.07);
uniform vec3 c_moss : source_color = vec3(0.25, 0.28, 0.19);
uniform vec3 c_rock : source_color = vec3(0.25, 0.23, 0.22);
uniform vec3 c_dirt : source_color = vec3(0.56, 0.42, 0.30);
uniform vec3 c_mud : source_color = vec3(0.26, 0.24, 0.18);
uniform vec3 c_meadow : source_color = vec3(0.29, 0.36, 0.14);
uniform vec3 c_road : source_color = vec3(0.80, 0.67, 0.47);   // dusty ochre roads and paths
uniform vec3 seafloor_color : source_color = vec3(0.90, 0.85, 0.70);
uniform vec3 seagrass_color : source_color = vec3(0.36, 0.42, 0.24);
uniform vec3 canopy_color : source_color = vec3(0.07, 0.17, 0.04);

uniform vec4 roads[24];          // segments x0, z0, x1, z1
uniform int road_count = 0;
uniform float road_width = 2.5;   // island.gd sets Island.ROAD_WIDTH
uniform vec4 paths[32];          // village footpaths (segments), narrower than roads
uniform int path_count = 0;
uniform float path_width = 1.3;

varying vec3 v_world;
varying vec3 v_wnormal;
varying vec4 v_zone;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wnormal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	v_zone = vec4(UV, UV2);
}

float seg_dist(vec2 p, vec4 s) {
	vec2 a = s.xy;
	vec2 b = s.zw;
	vec2 ab = b - a;
	float t = clamp(dot(p - a, ab) / max(dot(ab, ab), 1e-4), 0.0, 1.0);
	return length(p - a - ab * t);
}

// Two decorrelated taps per layer (scale + rotation), blended by a world noise.
// Explicit gradients: the layer loop branches per pixel.
vec4 tap(float layer, vec2 p, vec2 dx, vec2 dy, float scale, float mixk, bool want_normal, out vec3 nrm) {
	mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	float s2 = scale * 2.37;
	vec2 uv1 = p / scale;
	vec2 uv2 = rot * p / s2 + vec2(0.37, 0.71);
	vec2 dx1 = dx / scale;
	vec2 dy1 = dy / scale;
	vec2 dx2 = rot * dx / s2;
	vec2 dy2 = rot * dy / s2;
	vec4 a = mix(textureGrad(albedo_tex, vec3(uv1, layer), dx1, dy1), textureGrad(albedo_tex, vec3(uv2, layer), dx2, dy2), mixk);
	nrm = vec3(0.0, 0.0, 1.0);
	if (want_normal) {
		vec3 n1 = textureGrad(normal_tex, vec3(uv1, layer), dx1, dy1).xyz * 2.0 - 1.0;
		vec3 n2 = textureGrad(normal_tex, vec3(uv2, layer), dx2, dy2).xyz * 2.0 - 1.0;
		n2.xy = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * n2.xy;
		nrm = normalize(mix(n1, n2, mixk));
	}
	return a;
}

void fragment() {
	vec4 w = COLOR;
	vec2 p = v_world.xz;
	float h = v_world.y;
	float dist = length(v_world - CAMERA_POSITION_WORLD);
	vec3 n_fine = texture(detail_tex, p / 9.0).rgb;
	vec3 n_mid = texture(detail_tex, p / 61.0).rgb;
	vec3 n_far = texture(detail_tex, p / 433.0).rgb;
	float dry = v_zone.x;
	float mont = v_zone.y;
	float mang = v_zone.z;
	float cult = v_zone.w;

	// ---------------------------------------------------------------- weights
	float slope = 1.0 - v_wnormal.y;
	float rock = clamp(max(w.b, smoothstep(0.30, 0.48, slope + (n_mid.r - 0.5) * 0.18)), 0.0, 1.0);
	float sand = smoothstep(0.30, 0.70, w.r + (n_mid.r - 0.5) * 0.45 + (n_fine.g - 0.5) * 0.12) * (1.0 - rock * 0.7);
	float wet = (1.0 - smoothstep(0.1, 1.1, h + (n_fine.r - 0.5) * 0.3)) * sand;
	float forest = smoothstep(0.15, 0.85, w.g + (n_mid.r - 0.5) * 0.35);
	// Wide, noisy hand-over so dry patches fade out over 50-100 m instead of cookie-cutter edges.
	// (No fine-scale term: it read as a dotted speckle along the edges.)
	float dryk = smoothstep(-0.12, 1.1, dry + (n_far.b - 0.5) * 0.45 + (n_mid.g - 0.5) * 0.3);
	// Laterite: a few large, soft bare patches in the dry scrub.
	float dirt = dryk * smoothstep(0.58, 0.88, texture(detail_tex, p / 97.0).g * 0.7 + n_far.r * 0.4) * 0.45;
	float road = 0.0;
	for (int i = 0; i < min(road_count, 24); i++) {
		float rd = seg_dist(p, roads[i]);
		road = max(road, 1.0 - smoothstep(road_width * 0.6, road_width * (1.0 + 0.3 * n_fine.r), rd));
	}
	for (int i = 0; i < min(path_count, 32); i++) {
		float pd = seg_dist(p, paths[i]);
		road = max(road, 0.85 * (1.0 - smoothstep(path_width * 0.4, path_width * (1.0 + 0.5 * n_fine.g), pd)));
	}

	// layer weights (sum normalised below)
	float wl[10];
	float land = 1.0 - sand;
	float vegetated = land * (1.0 - rock);
	wl[0] = sand * (1.0 - wet) * (1.0 - mang);
	wl[1] = sand * wet * (1.0 - mang);
	float grassy = vegetated * (1.0 - forest) * (1.0 - mang);
	wl[2] = grassy * (1.0 - dryk) * (1.0 - cult);
	wl[3] = grassy * dryk;
	wl[9] = grassy * (1.0 - dryk) * cult;
	wl[4] = vegetated * forest * (1.0 - mang);
	// Moss on wet / montane rock; bare dark basalt and scree towards the summit and crater.
	wl[5] = land * rock * clamp(mont + forest * 0.5 + (1.0 - dryk) * 0.3 - 2.0 * smoothstep(300.0, 350.0, h), 0.0, 1.0);
	wl[6] = land * rock - wl[5];
	wl[7] = (grassy + wl[4] * 0.3) * dirt;
	wl[2] *= 1.0 - dirt; wl[3] *= 1.0 - dirt; wl[9] *= 1.0 - dirt;
	wl[8] = mang;
	// roads on top
	for (int i = 0; i < 10; i++) {
		wl[i] *= 1.0 - road;
	}
	wl[7] += road;
	// Share of the dirt layer that is road (dusty ochre) rather than laterite patches.
	float road_share = clamp(road / max(wl[7], 1e-3), 0.0, 1.0);

	vec3 tints[10] = vec3[10](c_sand, c_wet, c_grass, c_dry, c_forest, c_moss, c_rock, c_dirt, c_mud, c_meadow);
	float scales[10] = float[10](5.0, 6.0, 7.0, 6.5, 6.0, 8.0, 7.0, 6.0, 7.0, 6.0);

	// ------------------------------------------------------------- sampling
	float total = 0.0;
	vec3 col = vec3(0.0);
	vec3 nts = vec3(0.0);
	float textured = 1.0 - smoothstep(tex_detail_range * 0.6, tex_detail_range, dist);
	float mixk = smoothstep(0.3, 0.7, texture(detail_tex, p / 37.0).b);
	bool want_n = dist < normal_range;
	vec2 dpx = dFdx(p);
	vec2 dpy = dFdy(p);
	for (int i = 0; i < 10; i++) {
		float wi = max(wl[i], 0.0);
		if (wi < 0.004) {
			continue;
		}
		vec3 tc = i == 7 ? mix(c_dirt, c_road, road_share) : tints[i];
		vec3 sample_c = vec3(0.46);
		if (textured > 0.0) {
			vec3 ln;
			vec4 a = tap(float(i), p, dpx, dpy, scales[i], mixk, want_n, ln);
			vec3 sa = a.rgb;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
			// The layers are normalised to a mean of 0.46 in sRGB. Forward+ decodes the
			// source_color array to linear (mean ~0.18), Compatibility hands the sRGB
			// values through: re-encode so both renderers get the same 0.46-relative
			// detail (otherwise Forward+ ground is ~2.5x too dark).
			sa = pow(max(sa, vec3(0.0)), vec3(1.0 / 2.2));
#endif
			sample_c = mix(vec3(0.46), sa, textured);
			nts += ln * wi;
		}
		col += tc * (sample_c / 0.46) * wi;
		total += wi;
	}
	col /= max(total, 1e-3);
	nts /= max(total, 1e-3);

	// --------------------------------------------------- macro variation
	col *= 0.86 + 0.28 * n_far.r;
	col *= mix(vec3(1.0), vec3(1.08, 1.02, 0.86), smoothstep(0.55, 0.85, n_far.g) * (1.0 - sand) * 0.6);
	col *= 0.92 + 0.16 * n_mid.g;
	// Grassland: patchy sun-bleached / lush variation so open ground never reads as lawn.
	float grassw = (wl[2] + wl[3] + wl[9]) / max(total, 1e-3);
	vec3 n_g = texture(detail_tex, p / 17.0).rgb;
	col *= mix(vec3(1.0), mix(vec3(0.78, 0.82, 0.80), vec3(1.12, 1.06, 0.88), n_g.r) * (0.9 + 0.2 * n_fine.g), grassw);
	// Bare summit cone: the volcanic rock layer's photo hue reads rust-red in low sun; pull it
	// towards cool dark basalt above the tree line (Island.SUMMIT_BARE), keep some scree warmth.
	float basalt = max(wl[6], 0.0) / max(total, 1e-3) * smoothstep(280.0, 340.0, h);
	float lum = dot(col, vec3(0.30, 0.59, 0.11));
	col = mix(col, vec3(lum) * vec3(0.90, 0.92, 1.0) * 0.82, basalt * 0.7);
	// Scree streaks down the fall line and darker lava-flow tongues (procedural, so they read
	// from any distance, unlike the normal-map taps).
	// Polar frame round the crater: radius runs down the fall line of the cone. Whole repeat
	// counts round the circle keep the atan seam invisible.
	vec2 rv = p - crater_center;
	float rr = max(length(rv), 1.0);
	vec2 dd = rv / rr;
	vec2 ac = vec2(-dd.y, dd.x);
	float turn = atan(rv.y, rv.x) / 6.2831853 + 0.5;
	float strk = texture(detail_tex, vec2(turn * 209.0, rr / 80.0), 1.5).g;
	float tongue = smoothstep(0.56, 0.72, texture(detail_tex, vec2(turn * 31.0, rr / 450.0), 1.0).b);
	col *= mix(1.0, (0.74 + 0.52 * strk) * (1.0 - 0.38 * tongue), basalt);
	float basalt_rib = (strk - 0.5) * basalt;
	// Pale ash and sulphur-yellow crust round the crater vents.
	float cd = length(p - crater_center);
	float sulf = (1.0 - smoothstep(50.0, 125.0, cd)) * smoothstep(0.42, 0.68, n_mid.b + 0.25 * (n_fine.g - 0.5));
	vec3 sulf_c = vec3(0.66, 0.61, 0.36);
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	sulf_c = pow(sulf_c, vec3(2.2));  // the terrain colour is linear in Forward+
#endif
	col = mix(col, sulf_c * (0.8 + 0.4 * n_fine.r), sulf * 0.65 * land);
	// From height the forest floor reads as dark canopy (trees stand on it).
	col = mix(col, canopy_color * (0.75 + 0.5 * n_mid.g), forest * (1.0 - mang) * smoothstep(250.0, 1500.0, dist) * 0.7);
	// wet sand gloss band, darker waterline
	col *= 1.0 - 0.18 * wet * (1.0 - smoothstep(0.0, 0.5, h));

	if (h < 0.0) {
		vec3 floor_c = seafloor_color * (0.85 + 0.25 * n_mid.r);
		floor_c = mix(floor_c, seagrass_color * (0.8 + 0.4 * n_fine.g), w.g * smoothstep(0.3, 0.6, n_mid.g));
		col = mix(col, floor_c, smoothstep(0.0, -0.8, h) * (1.0 - mang * 0.7));
	}

	// ------------------------------------------------------------ normal
	vec3 wn = v_wnormal;
	// Basalt ribs along the fall line (all distances).
	wn = normalize(wn + vec3(ac.x, 0.0, ac.y) * basalt_rib * 0.6);
	if (want_n) {
		float k = normal_strength * (1.0 - smoothstep(normal_range * 0.15, normal_range, dist));
		wn = normalize(wn + vec3(nts.x, 0.0, -nts.y) * k);
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ALBEDO = col;
	ROUGHNESS = mix(0.95, 0.45, wet);
	SPECULAR = mix(0.25, 0.5, wet);
}
