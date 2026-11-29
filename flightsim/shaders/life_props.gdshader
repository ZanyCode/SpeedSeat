// Life module static props (easter eggs, beach furniture, boats). Vertex-coloured like
// world_props.gdshader: COLOR.rgb = albedo (sRGB), COLOR.a = roughness.
// UV2.x selects a material kind: 0 plain, 1 lamp (glows with `lights`), 2 always glowing,
// 3 gold (metallic sparkle), 4 water (glossy, shimmering), 5 planked wood (UV.y = height in m,
// plank seams every 0.4 m with per-plank tint), 6 sail cloth (UV = panel coords, seams and
// light through the cloth), 7 painted hull (UV.y = height above the waterline in m: bottom
// paint below, a dark boot stripe at the waterline; UV.x = depth below the gunwale in m:
// a light sheer stripe), 8 polished metal (aircraft aluminium), 9 basalt (dark rock with
// vertical column seams from UV.x, moss on upward faces), 10 foliage (two-tone, backlit),
// 11 corrugated tin (ribs + rust streaks, mark.y = rust), 12 window (dark glass, lamp-lit at night).
shader_type spatial;
render_mode cull_back;

uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;
uniform float lights = 0.0;  // 0 = day, 1 = night (set by life.gd from the hour)

varying vec3 v_world;
varying vec2 v_mark;
varying vec3 v_wn;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_mark = UV2;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

float hash1(float x) {
	return fract(sin(x * 127.1) * 43758.5453);
}

void fragment() {
	vec3 c = COLOR.rgb;
	c = c * c;
	float n = texture(detail_tex, v_world.xz / 3.1 + v_world.y / 5.3).r;
	int kind = int(v_mark.x + 0.5);
	ALBEDO = c * (0.9 + 0.2 * n);
	ROUGHNESS = clamp(COLOR.a, 0.05, 1.0);
	SPECULAR = mix(0.7, 0.3, COLOR.a);
	if (kind == 1) {
		EMISSION = c * lights * 5.0;
	} else if (kind == 2) {
		EMISSION = c * 2.5;
	} else if (kind == 3) {
		METALLIC = 0.85;
		ROUGHNESS = 0.22;
		float sp = sin(TIME * 2.7 + v_world.x * 3.1 + v_world.z * 2.3) * sin(TIME * 1.9 - v_world.y * 4.7);
		EMISSION = c * (0.25 + 1.6 * smoothstep(0.75, 0.98, sp));
	} else if (kind == 5) {
		float h = UV.y / 0.4;
		float row = floor(h);
		float f = fract(h);
		float seam = smoothstep(0.0, 0.07, f) * smoothstep(1.0, 0.93, f);
		float tintv = 0.82 + 0.3 * hash1(row + floor(UV.x / 6.0 + hash1(row) * 3.0) * 7.0);
		// Fade the seams out where boards get thinner than a pixel (no moire at distance).
		float aa = 1.0 - smoothstep(0.25, 0.7, fwidth(h));
		ALBEDO = c * mix(0.93, tintv * mix(0.45, 1.0, seam), aa) * (0.9 + 0.2 * n);
	} else if (kind == 6) {
		float seam = 1.0 - 0.18 * (1.0 - smoothstep(0.0, 0.04, abs(fract(UV.y * 5.0) - 0.5) * 2.0 - 0.9));
		float edge = smoothstep(0.0, 0.05, min(min(UV.x, 1.0 - UV.x), min(UV.y, 1.0 - UV.y)));
		ALBEDO = c * seam * mix(0.8, 1.0, edge) * (0.94 + 0.12 * n);
		BACKLIGHT = c * 0.45;
		SPECULAR = 0.2;
	} else if (kind == 7) {
		vec3 bottom = vec3(0.42, 0.10, 0.08) * vec3(0.42, 0.10, 0.08);
		float boot = step(-0.02, UV.y) * step(UV.y, 0.14);
		vec3 col = mix(c, bottom, step(UV.y, -0.02));
		col = mix(col, vec3(0.02), boot);
		col = mix(col, mix(c, vec3(0.9), 0.75) * 0.9, step(UV.x, 0.16) * step(0.05, UV.x));
		ALBEDO = col * (0.95 + 0.1 * n);
		ROUGHNESS = mix(ROUGHNESS, 0.9, step(UV.y, -0.02));
	} else if (kind == 8) {
		METALLIC = 0.75;
		ROUGHNESS = 0.28 + 0.25 * n;
		ALBEDO = c * (0.85 + 0.3 * n);
	} else if (kind == 9) {
		// Basalt: UV.x face seams, UV.y height above the pool, v_mark.y top height above the
		// pool on the sides (-1 on the top faces).
		float col_id = floor(UV.x);
		float seam = smoothstep(0.0, 0.06, fract(UV.x)) * smoothstep(1.0, 0.94, fract(UV.x));
		float band = 0.85 + 0.3 * hash1(col_id + floor(v_world.y / 3.5) * 13.0);
		float n2 = texture(detail_tex, v_world.xz / 37.0 + v_world.y / 29.0).r;
		float n3 = texture(detail_tex, v_world.xz / 7.0 + v_world.y / 4.0).g;
		// Cool grey-black basalt (no warm brown), soft irregular vertical seams and
		// horizontal joints at uneven spacing per column, moss and ferns on the ledges above.
		float gl = dot(c, vec3(0.333));
		vec3 rockc = mix(vec3(gl), c, 0.25) * vec3(0.92, 0.96, 1.04) * 0.5;
		rockc *= band * mix(0.72, 1.0, seam * (0.6 + 0.4 * n2)) * (0.8 + 0.35 * n3);
		float jy = v_world.y / (2.6 + 2.6 * hash1(col_id * 1.7)) + hash1(col_id * 3.1) + (n3 - 0.5) * 0.25;
		float jf = fract(jy);
		float joint = 1.0 - smoothstep(0.015, 0.07, jf);
		rockc *= 1.0 - 0.6 * joint;
		rockc *= 0.88 + 0.24 * hash1(col_id + floor(jy) * 7.0);
		// Wet, darker stone close to the water and in the fall's spray (COLOR.a = spray).
		float above = UV.y + (n3 - 0.5) * 1.6;
		float wet = 1.0 - smoothstep(0.3, 3.5, above);
		wet = max(wet, COLOR.a * (0.55 + 0.45 * n3));
		rockc *= mix(1.0, 0.55, wet);
		vec3 moss_c = mix(vec3(0.04, 0.07, 0.02), vec3(0.09, 0.12, 0.04), n2) * (0.7 + 0.45 * n);
		vec3 grass_c = mix(vec3(0.06, 0.10, 0.03), vec3(0.10, 0.14, 0.04), n3);
		float moss;
		if (v_mark.y < 0.0) {
			// Top caps: grass and moss with a little rock showing through.
			moss = smoothstep(0.4, 0.62, n * 0.6 + n2 * 0.6 + (n3 - 0.5) * 0.4);
			// Deep olive / wet near-black green caps, never lime.
			moss_c = mix(moss_c, grass_c, smoothstep(0.4, 0.7, n2)) * 0.75;
		} else {
			// Moss drips down from the tops and grows in cracks, more on the shaded, damp faces.
			float below = v_mark.y - UV.y;
			float drip = 1.0 - smoothstep(0.0, 1.0 + 2.2 * n3, below);
			float patches = smoothstep(0.6, 0.78, n2 * 0.6 + n3 * 0.6) * (1.0 - wet);
			moss = max(drip * smoothstep(0.25, 0.55, n3 + 0.15), patches);
			moss = max(moss, smoothstep(0.55, 0.85, v_wn.y + (n - 0.5) * 0.6));
			// Ledges: a band of moss / fern above each joint.
			float ledge = smoothstep(0.07, 0.1, jf) * (1.0 - smoothstep(0.1, 0.22 + 0.1 * n2, jf));
			moss = max(moss, ledge * smoothstep(0.35, 0.6, n2 + 0.3 * n) * (1.0 - wet * 0.7));
		}
		ALBEDO = mix(rockc, moss_c, moss);
		// Varied dry roughness (no sky wash-out in Forward+), a wet sheen in the spray.
		float rough = clamp(0.72 + 0.25 * n2 - 0.18 * n3, 0.5, 0.95);
		ROUGHNESS = mix(mix(rough, 0.2, wet), 0.97, moss);
		SPECULAR = mix(0.3, 0.6, wet) * (1.0 - moss * 0.8);
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
		// Compatibility gets much less sky ambient on these faces: a small lift keeps the
		// shading readable (Forward+ needs no help).
		EMISSION = ALBEDO * 0.3;
#endif
	} else if (kind == 11) {
		// Corrugated tin roof: UV.x = metres along the eave (across the ribs), UV.y = metres
		// down the slope, mark.y = rust amount. Ribs fade out where they would alias.
		float fw = fwidth(UV.x);
		float rib = sin(UV.x * 6.2832 / 0.076) * (1.0 - smoothstep(0.015, 0.05, fw));
		float streak = texture(detail_tex, vec2(UV.x * 0.45, UV.y * 0.06 + v_mark.y * 3.1)).r;
		float patch = texture(detail_tex, UV * vec2(0.21, 0.33) + v_mark.y).g;
		float rust = (smoothstep(0.7, 0.4, streak + (1.0 - v_mark.y) * 0.4 - UV.y * 0.05) * 0.55
			+ smoothstep(0.62, 0.85, patch) * 0.45) * v_mark.y;
		vec3 rc = vec3(0.20, 0.085, 0.04) * (0.75 + 0.5 * patch);
		ALBEDO = mix(c, rc, clamp(rust, 0.0, 1.0)) * (0.92 + 0.14 * rib) * (0.9 + 0.2 * n);
		METALLIC = 0.25 * (1.0 - rust);
		ROUGHNESS = mix(0.42, 0.85, clamp(rust, 0.0, 1.0));
		SPECULAR = 0.45;
	} else if (kind == 12) {
		// Window: dark glass with a white cross bar; COLOR = lamp colour behind it (black = unlit).
		vec2 q = abs(fract(UV) - 0.5);
		float bar = step(0.46, max(q.x, q.y)) + step(q.x, 0.035) + step(q.y, 0.035);
		bar = clamp(bar, 0.0, 1.0);
		vec3 glass = vec3(0.015, 0.02, 0.025) + c * 0.05;
		ALBEDO = mix(glass, vec3(0.85), bar);
		ROUGHNESS = mix(0.1, 0.7, bar);
		SPECULAR = mix(0.6, 0.4, bar);
		EMISSION = c * lights * 5.0 * (0.8 + 0.4 * n) * (1.0 - bar);
	} else if (kind == 10) {
		ALBEDO = c * (0.75 + 0.5 * n);
		BACKLIGHT = c * 0.6;
		SPECULAR = 0.25;
	} else if (kind == 4) {
		vec2 p = v_world.xz + v_world.y * 0.7;
		float r = texture(detail_tex, p / 9.0 + vec2(0.0, TIME * 0.35)).r;
		ALBEDO = c * (0.75 + 0.5 * r);
		ROUGHNESS = 0.06;
		SPECULAR = 0.6;
		EMISSION = c * 0.15 * r;
	}
}
