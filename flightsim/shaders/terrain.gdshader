// Island terrain: vertex-colour material weights (R sand, G jungle, B rock, A macro
// variation) blended with slope/height rules and procedural detail noise.
// Works on gl_compatibility and forward_plus.
shader_type spatial;
render_mode cull_back;

uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;

uniform vec3 sand_color : source_color = vec3(0.93, 0.86, 0.68);
uniform vec3 wet_sand_color : source_color = vec3(0.70, 0.60, 0.44);
uniform vec3 seafloor_color : source_color = vec3(0.90, 0.85, 0.70);
uniform vec3 seagrass_color : source_color = vec3(0.36, 0.42, 0.24);
uniform vec3 grass_color : source_color = vec3(0.22, 0.36, 0.09);
uniform vec3 dry_grass_color : source_color = vec3(0.45, 0.44, 0.22);
uniform vec3 jungle_color : source_color = vec3(0.055, 0.165, 0.035);
uniform vec3 jungle_color2 : source_color = vec3(0.11, 0.235, 0.05);
uniform vec3 rock_color : source_color = vec3(0.36, 0.32, 0.29);
uniform vec3 rock_color2 : source_color = vec3(0.50, 0.44, 0.38);

varying vec3 v_world;
varying vec3 v_wnormal;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wnormal = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec4 w = COLOR;
	vec2 p = v_world.xz;
	vec3 n_fine = texture(detail_tex, p / 9.0).rgb;
	vec3 n_mid = texture(detail_tex, p / 61.0).rgb;
	vec3 n_far = texture(detail_tex, p / 433.0).rgb;
	float macro = w.a;

	// Grassland / jungle.
	vec3 grass = mix(grass_color, dry_grass_color, smoothstep(0.35, 0.8, n_far.b * 0.6 + (1.0 - macro) * 0.5));
	// Patchy meadow: sun-dried patches and lusher hollows at a few tens of metres, plus
	// fine clumps, so open grass (around the airport) is not a flat uniform lawn.
	grass = mix(grass, dry_grass_color * 1.08, smoothstep(0.42, 0.78, n_mid.b) * 0.5);
	grass *= 0.86 + 0.26 * n_mid.g;
	grass *= 0.9 + 0.2 * texture(detail_tex, p / 3.1).b;
	vec3 jungle = mix(jungle_color, jungle_color2, smoothstep(0.3, 0.7, n_mid.r));
	// Canopy clumps: darker cellular blotches.
	jungle *= mix(0.65, 1.15, smoothstep(0.15, 0.6, n_mid.g));
	// Fine crown texture: small light/dark blobs so the floor between trees reads as canopy.
	jungle *= mix(0.8, 1.12, smoothstep(0.3, 0.7, texture(detail_tex, p / 23.0).g));
	// Deep forest floor = shade between the crowns: darker and cooler, so the tree crowns
	// above it stand out as a lit canopy (bright crowns over dark gaps, as seen from the air).
	jungle *= mix(1.0, 0.7, smoothstep(0.55, 0.95, w.g));
	vec3 col = mix(grass, jungle, smoothstep(0.1, 0.9, w.g + (n_mid.r - 0.5) * 0.4));
	col *= 0.86 + 0.28 * n_fine.r;

	// Rock on steep slopes and the volcano summit.
	float slope = 1.0 - v_wnormal.y;
	float rock = max(w.b, smoothstep(0.30, 0.48, slope + (n_mid.r - 0.5) * 0.15));
	vec3 rock_c = mix(rock_color, rock_color2, n_fine.g) * (0.8 + 0.35 * n_mid.b);
	col = mix(col, rock_c, clamp(rock, 0.0, 1.0));

	// Beach sand, wet sand near the waterline, sea floor below.
	float h = v_world.y;
	// Sand: wind ripples, darker drift lines and fine grain, so beaches are not flat paint.
	float rip = sin(dot(p, vec2(0.83, 0.55)) * 2.6 + n_mid.r * 9.0) * 0.5 + 0.5;
	vec3 sand = sand_color * (0.9 + 0.12 * n_fine.r) * (0.96 + 0.06 * rip);
	sand *= 0.92 + 0.1 * texture(detail_tex, p / 2.2).g;
	sand = mix(sand, sand * vec3(0.9, 0.86, 0.8), smoothstep(0.55, 0.8, n_mid.b) * 0.5);
	float sand_w = smoothstep(0.35, 0.65, w.r + (n_mid.r - 0.5) * 0.35);
	col = mix(col, sand, sand_w * (1.0 - rock * 0.7));
	float wet = (1.0 - smoothstep(0.15, 0.9, h)) * sand_w;
	col = mix(col, wet_sand_color, wet);
	if (h < 0.0) {
		vec3 floor_c = seafloor_color * (0.85 + 0.25 * n_mid.r);
		floor_c = mix(floor_c, seagrass_color * (0.8 + 0.4 * n_fine.g), w.g * smoothstep(0.3, 0.6, n_mid.g));
		col = mix(wet_sand_color, floor_c, smoothstep(0.0, -0.8, h));
	}

	ALBEDO = col;
	ROUGHNESS = mix(0.95, 0.55, wet);
	SPECULAR = 0.25;
}
