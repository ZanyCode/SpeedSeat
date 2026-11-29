// Glossy aircraft paint with procedural livery (two-tone stripe, fin swoosh, registration),
// skin panel seams and rivet rows (analytic, bump-mapped through screen-space derivatives),
// and wear: panel-to-panel tint, mottling, exhaust / oil streaks, wheel dirt, scuffs.
// UV  = rest (z, y) in body metres, UV2 = (livery flag, rest x). Back faces are drawn as the
// cabin lining (dark plastic at the front, beige walls, fabric headliner), so the fuselage
// shell doubles as the cockpit walls.
// Flags: 0 none, 1 fuselage, 2 fin, 3 wing, 4 stabilizer, 5 wheel fairing.
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

uniform vec4 stripe_main : source_color = vec4(0.04, 0.14, 0.40, 1.0);
uniform vec4 stripe_accent : source_color = vec4(0.0, 0.58, 0.60, 1.0);
uniform vec4 interior_color : source_color = vec4(0.60, 0.56, 0.50, 1.0);
uniform vec4 interior_front : source_color = vec4(0.20, 0.205, 0.215, 1.0);
uniform vec3 sky_fill = vec3(0.30, 0.31, 0.33);   // cabin sky fill, see aircraft_interior.gdshader
uniform float cabin_light = 1.0;
uniform float ambient_keep = 1.0;    // see aircraft_interior.gdshader
uniform float wear = 1.0;
uniform sampler2D reg_tex : hint_default_black, filter_linear_mipmap, repeat_disable;
uniform sampler2D detail : hint_default_black, filter_linear_mipmap, repeat_enable;
uniform sampler2D cabin_detail : hint_default_black, filter_linear_mipmap, repeat_enable;
// Registration box on the rear fuselage: z0, z1, y0, y1 (body metres).
uniform vec4 reg_rect = vec4(2.35, 3.85, 0.0, 0.29);

varying vec2 liv;
varying vec2 lflag;
varying vec3 model_n;

void vertex() {
	liv = UV;
	lflag = UV2;
	model_n = NORMAL;
}

float band(float v, float a, float b) {
	float w = max(fwidth(v), 1e-4);
	return smoothstep(a - w, a + w, v) * (1.0 - smoothstep(b - w, b + w, v));
}

float hash1(float n) {
	return fract(sin(n * 127.1 + 31.7) * 43758.5453);
}

// Distance (m) to the nearest of a set of lines v = k * spacing + offset.
float rep_d(float v, float spacing, float offset) {
	float q = (v - offset) / spacing;
	return abs(q - round(q)) * spacing;
}

// Rivet row along a seam: dots of radius r spaced s along `along`, at distance `across`
// from the seam line. Returns a 0..1 dome height.
float rivets(float along, float across, float s, float r, float mpp, inout float line) {
	// Far away the row reads as a faint line (average of the dots and their shadows).
	line = max(line, 1.0 - smoothstep(0.0, max(r * 1.5, mpp), abs(across)));
	float q = along / s;
	float da = (q - round(q)) * s;
	float d = length(vec2(da, across));
	return clamp(1.0 - d / r, 0.0, 1.0);
}

vec3 bump(vec3 n, vec3 pos, float h) {
	vec3 dpdx = dFdx(pos);
	vec3 dpdy = dFdy(pos);
	float dhdx = dFdx(h);
	float dhdy = dFdy(h);
	vec3 r1 = cross(dpdy, n);
	vec3 r2 = cross(n, dpdx);
	float det = dot(dpdx, r1);
	vec3 grad = sign(det) * (dhdx * r1 + dhdy * r2);
	return normalize(abs(det) * n - grad);
}

vec4 tri(sampler2D tex, vec3 p, vec3 n, float scale) {
	vec3 w = pow(abs(n), vec3(4.0));
	w /= (w.x + w.y + w.z + 1e-5);
	return texture(tex, p.zy * scale) * w.x + texture(tex, p.xz * scale) * w.y + texture(tex, p.xy * scale) * w.z;
}

void fragment() {
	vec3 col = COLOR.rgb;
	float rough = 0.3;
	float spec = 0.55;
	float z = liv.x;
	float y = liv.y;
	float x = lflag.y;
	float ax = abs(x);
	vec3 pos = vec3(x, y, z);
	vec3 mn = normalize(model_n);
	int flag = int(lflag.x + 0.5);
	if (FRONT_FACING) {
		// --- Livery ---------------------------------------------------------------------
		if (flag == 1) {
			float yc = -0.13 + 0.36 * smoothstep(3.5, 5.4, z);
			col = mix(col, stripe_main.rgb, band(y, yc - 0.075, yc + 0.075));
			col = mix(col, stripe_accent.rgb, band(y, yc - 0.125, yc - 0.098));
			vec2 ruv = vec2((z - reg_rect.x) / (reg_rect.y - reg_rect.x),
					(reg_rect.w - y) / (reg_rect.w - reg_rect.z));
			if (x > 0.0) {
				ruv.x = 1.0 - ruv.x;
			}
			if (ruv.x > 0.0 && ruv.x < 1.0 && ruv.y > 0.0 && ruv.y < 1.0) {
				col = mix(col, stripe_main.rgb, texture(reg_tex, ruv).r);
			}
		} else if (flag == 2) {
			float q = y - 0.55 * (z - 5.0);
			col = mix(col, stripe_main.rgb, band(q, 0.80, 1.02));
			col = mix(col, stripe_accent.rgb, band(q, 1.06, 1.11));
		}
		// --- Skin panels: seams (grooves) and rivet rows ----------------------------------
		float mpp = max(length(fwidth(pos)), 1e-5);        // metres per pixel
		float fade = 1.0 - smoothstep(0.0015, 0.006, mpp);  // bump detail only up close
		float g_line = 0.0;
		float seam = 1e3;
		float riv = 0.0;
		float panel_id = 0.0;
		if (flag == 1) {
			// Station seams along the fuselage, cowling / firewall joint.
			float st[6] = float[](-1.20, 1.55, 2.45, 3.30, 4.10, 4.75);
			for (int i = 0; i < 6; i++) {
				float d = abs(z - st[i]);
				seam = min(seam, d);
				if (i > 0) {
					riv = max(riv, rivets(y, z - st[i] - 0.014, 0.035, 0.0022, mpp, g_line));
				}
				panel_id += step(st[i], z);
			}
			// Doors (both sides): front, rear and bottom edges.
			if (ax > 0.3 && y < 0.15 && y > -0.53) {
				if (z > -0.97 && z < 0.42) {
					seam = min(seam, min(abs(z + 0.945), abs(z - 0.40)));
				}
			}
			if (ax > 0.3 && z > -0.945 && z < 0.40) {
				seam = min(seam, abs(y + 0.53));
				panel_id += 10.0 * step(-0.53, y) * step(y, 0.15);
			}
			// Longitudinal seam on the aft fuselage + rivets.
			if (z > 0.40) {
				seam = min(seam, abs(y + 0.30));
				riv = max(riv, rivets(z, y + 0.30 - 0.012, 0.035, 0.0022, mpp, g_line));
			}
			// Cowling: horizontal split with quarter-turn fasteners, oil door on top.
			if (z < -1.20) {
				seam = min(seam, abs(y - 0.02));
				riv = max(riv, rivets(z, y - 0.02 - 0.012, 0.09, 0.0045, mpp, g_line));
				float oz = max(abs(z + 1.60) - 0.14, ax - 0.13);
				if (y > 0.1) {
					seam = min(seam, abs(oz));
				}
				panel_id += 20.0;
			}
		} else if (flag == 3) {
			// Wing: chordwise rib lines and spanwise spar lines (riveted).
			float le = ax < 2.6 ? -0.45 : mix(-0.45, 0.04, (ax - 2.6) / 2.8);
			float ch = 1.18 - le;
			float u = (z - le) / ch;
			if (ax > 0.6 && ax < 5.3) {
				float dr = rep_d(ax, 0.33, 0.6);
				riv = max(riv, rivets(z, dr, 0.04, 0.0022, mpp, g_line));
				seam = min(seam, rep_d(ax, 1.32, 0.6));
				panel_id = floor((ax - 0.6) / 1.32);
			}
			float sp[3] = float[](0.12, 0.25, 0.70);
			for (int i = 0; i < 3; i++) {
				float d = abs(u - sp[i]) * ch;
				if (i == 0) {
					seam = min(seam, d);
				} else {
					riv = max(riv, rivets(ax, d, 0.04, 0.0022, mpp, g_line));
				}
			}
		} else if (flag == 4) {
			float dr = rep_d(ax, 0.29, 0.15);
			riv = max(riv, rivets(z, dr, 0.04, 0.002, mpp, g_line));
			riv = max(riv, rivets(ax, abs(z - 4.72), 0.04, 0.002, mpp, g_line));
		} else if (flag == 2) {
			float dr = rep_d(y, 0.25, 0.30);
			riv = max(riv, rivets(z, dr, 0.04, 0.002, mpp, g_line));
		} else if (flag == 5) {
			seam = abs(y - (-1.01 + 0.07));
		}
		float sw = max(mpp * 1.2, 0.0009);
		float groove = (1.0 - smoothstep(sw * 0.5, sw * 1.5, seam)) * clamp(0.0016 / mpp, 0.2, 1.0);
		float line_far = g_line * clamp(0.003 / mpp, 0.15, 1.0) * (1.0 - fade * 0.7);
		riv *= fade;
		// --- Wear -----------------------------------------------------------------------
		vec4 d = tri(detail, pos, mn, 0.45);
		vec4 df = tri(detail, pos, mn, 2.2);
		float mott = d.r;
		// Panels painted at different times differ very slightly in shade.
		float tint = (hash1(panel_id + float(flag) * 7.0) - 0.5) * 0.035;
		col *= 1.0 + tint + (mott - 0.5) * 0.06 * wear;
		col = mix(col, col * vec3(1.0, 0.985, 0.95), smoothstep(0.4, 0.9, mott) * 0.5 * wear);
		float dirt = 0.0;
		float soot = 0.0;
		vec3 dirt_col = vec3(0.30, 0.27, 0.23);
		if (flag == 1) {
			// Exhaust soot along the right side of the belly, oil mist under the cowling.
			vec2 sp2 = vec2(x * 3.0, z * 0.25);
			float stk = texture(detail, sp2).g;
			// The plume widens and fades towards the tail; streaky along the airflow.
			float ex_w = 0.20 + 0.06 * max(z + 1.3, 0.0);
			float ex = exp(-pow((x - 0.18) / ex_w, 2.0)) * smoothstep(-1.55, -1.3, z) * (1.0 - smoothstep(0.8, 4.2, z))
				* smoothstep(-0.30, -0.58, y);
			soot = ex * (0.25 + 0.75 * stk) * (1.0 - 0.5 * smoothstep(-1.0, 2.5, z));
			dirt = max(dirt, ex * (0.35 + 0.65 * stk) * 0.5);
			float oil = smoothstep(-0.30, -0.55, y) * (1.0 - smoothstep(-1.0, 0.2, z)) * smoothstep(-2.2, -1.7, z);
			dirt = max(dirt, oil * (0.3 + 0.7 * stk) * 0.6);
			// General belly grime and boot scuffs under the doors.
			dirt = max(dirt, smoothstep(-0.42, -0.66, y) * 0.38 * (0.45 + df.b) * (0.75 + 0.5 * stk));
			float scuff = step(ax, 0.6) * smoothstep(-0.35, -0.5, y) * step(-0.6, z) * step(z, 0.4);
			dirt = max(dirt, scuff * df.a * 0.8);
		} else if (flag == 5) {
			// Wheel fairings: mud spray on the lower / rear half.
			dirt = smoothstep(-1.0, -1.1, y + (z - 0.35) * 0.15) * (0.4 + 0.6 * df.b) * 0.8;
			dirt = max(dirt, smoothstep(-0.95, -1.12, y) * 0.3);
		} else if (flag == 3) {
			// Bugs / dust on the leading edge, walkway scuffs at the root.
			float le2 = ax < 2.6 ? -0.45 : mix(-0.45, 0.04, (ax - 2.6) / 2.8);
			dirt = max(dirt, (1.0 - smoothstep(0.0, 0.06, z - le2)) * df.b * 0.7);
			dirt = max(dirt, step(mn.y, -0.3) * 0.06 * d.g);
		} else if (flag == 0 && y < -0.7) {
			dirt = smoothstep(-0.7, -1.0, y) * 0.3 * (0.5 + df.b);
		}
		dirt *= wear;
		soot *= wear;
		col = mix(col, dirt_col * (0.6 + 0.4 * df.r), clamp(dirt, 0.0, 0.85));
		col = mix(col, vec3(0.085, 0.08, 0.075), clamp(soot * 0.8, 0.0, 0.8));
		col *= 1.0 - 0.45 * groove;
		col *= 1.0 - 0.12 * riv - 0.16 * line_far;
		float grime = max(dirt, soot);
		rough = 0.17 + 0.10 * mott + 0.55 * grime + 0.12 * df.a * wear;
		spec = 0.6 - 0.35 * grime;
		// Polished clear coat on clean paint: a crisp sun glint on the wings and fuselage.
		CLEARCOAT = 0.5 * (1.0 - grime) * (1.0 - 0.6 * groove);
		CLEARCOAT_ROUGHNESS = 0.12 + 0.1 * mott;
		NORMAL = bump(NORMAL, VERTEX, -groove * fade * 0.0005 + riv * 0.0004 + (df.b - 0.5) * 0.00002);
	} else {
		// Cabin lining (back faces): dark plastic at the front (around the panel and the
		// windscreen frame), beige vinyl walls (darker below the windows) and a fabric
		// headliner; lit like the rest of the cabin plus a soft bounce fill.
		float facing = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
		vec4 d = tri(cabin_detail, pos, mn, 6.0);
		float head = smoothstep(0.5, 0.62, y);
		float low = smoothstep(0.12, 0.0, y);
		col = interior_color.rgb * mix(1.0, 0.62, low);
		col *= mix(0.92 + 0.16 * d.r, 0.95 + 0.12 * d.g, head);
		col = mix(col, vec3(0.66, 0.64, 0.60), head * 0.6);
		col = mix(col, interior_front.rgb * (0.9 + 0.2 * d.b), 1.0 - smoothstep(-1.02, -0.92, z));
		col *= 1.0 - 0.07 * d.a;
		EMISSION = col * sky_fill * (0.45 + 0.55 * facing);
		rough = mix(0.7, 0.95, head);
		spec = 0.15;
		NORMAL = bump(NORMAL, VERTEX, mix(d.r, d.g, head) * 0.0003);
		AO = mix(0.6, 0.9, head) * ambient_keep;
	}
	ALBEDO = col;
	ROUGHNESS = rough;
	SPECULAR = spec;
}
