// Cockpit furniture: vertex-colour base tinted by a material id (UV2.x) with procedural surface
// detail from a tileable texture (cabin_detail.png: R leather, G fabric, B plastic stipple,
// A grime), sampled tri-planar in rest model space (UV = (z, y), UV2.y = x of the rest pose).
// The instrument panel face samples cockpit_atlas.png by planar projection of (x, y); placards
// use explicit UVs into the same atlas.
// Lighting: the sun's shadow map is far too coarse for the cabin (and noisy with soft shadows),
// so the cabin ignores it: light() lets the sun in only where the ray towards it leaves the
// cabin through a window (analytic test against the windscreen, side and rear windows, see
// cabin_sun()). Sky light through the windows is an emission fill (sky_fill, set from the sun
// and renderer by cessna_model.gd), so the cabin looks the same in Forward+ and Compatibility
// and with or without SSAO / shadows.
// Material ids (keep in sync with model_cockpit.gd M_*):
//   0 plastic   1 panel (atlas projection)   2 leather (COLOR.a = stitch coordinate)
//   3 fabric    4 carpet    5 vinyl trim    6 metal / chrome    7 rubber
//   8 atlas decal (explicit UV)   9 headliner
shader_type spatial;
render_mode specular_schlick_ggx;

uniform sampler2D detail : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float cabin_light = 1.0;
// Sky light entering through the windows (colour * strength), set by cessna_model.gd.
uniform vec3 sky_fill = vec3(0.30, 0.31, 0.33);
// Direction towards the sun in model space (set every frame by cessna_model.gd).
uniform vec3 sun_model = vec3(0.0, 1.0, 0.0);
// Share of the sky ambient that reaches the cabin (set per renderer by cessna_model.gd: the
// Forward+ sky ambient / reflections are much stronger than in Compatibility).
uniform float ambient_keep = 1.0;
// Panel projection: atlas uv = ((x - x0) * k, (y0 - y) * k) with k = px_per_m / 2048.
uniform vec3 panel_proj = vec3(-0.56, 0.30, 0.87890625);

varying vec3 rest_pos;
varying vec3 model_n;
varying flat float mat_id;
varying float sun_vis;
varying float spec_f0;

void vertex() {
	mat_id = UV2.x;
	rest_pos = vec3(UV2.y, UV.y, UV.x);
	model_n = NORMAL;
}

vec4 tri(vec3 p, vec3 n, float scale) {
	vec3 w = pow(abs(n), vec3(4.0));
	w /= (w.x + w.y + w.z + 1e-5);
	vec4 a = texture(detail, p.zy * scale);
	vec4 b = texture(detail, p.xz * scale);
	vec4 c = texture(detail, p.xy * scale);
	return a * w.x + b * w.y + c * w.z;
}

// Bump from a scalar height (metres) using screen-space derivatives (no tangents needed).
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

// 1 where the ray from p (model space) towards the sun leaves the cabin through glass, 0 where
// it hits the roof / wing, the panel / glare shield, pillars or the lower walls. Soft edges.
float cabin_sun(vec3 p, vec3 l) {
	const float BIG = 1e5;
	float tr = l.y > 1e-4 ? (0.80 - p.y) / l.y : BIG;
	float ts = abs(l.x) > 1e-4 ? (sign(l.x) * 0.56 - p.x) / l.x : BIG;
	// Windscreen: plane through the A-pillar line, z - y = -1.275 (> 0 inside the cabin).
	float dfw = l.z - l.y;
	float tf = dfw < -1e-4 ? (p.z - p.y + 1.275) / -dfw : BIG;
	float tb = l.z > 1e-4 ? (1.35 - p.z) / l.z : BIG;
	float t = min(min(tr, ts), min(tf, tb));
	vec3 e = p + l * t;
	float v = 0.0;
	if (t == ts) {
		float sill = mix(0.30, 0.15, smoothstep(-1.12, -0.80, e.z));
		v = smoothstep(sill - 0.01, sill + 0.03, e.y) * (1.0 - smoothstep(0.70, 0.76, e.y));
		v *= smoothstep(0.012, 0.03, abs(e.z - e.y + 1.26));          // A pillar
		v *= smoothstep(0.035, 0.055, abs(e.z - 0.42));                // B pillar
		v *= 1.0 - smoothstep(1.12, 1.22, e.z + (e.y - 0.15) * 0.4);   // end of the rear window
		v *= smoothstep(-1.24, -1.14, e.z);
	} else if (t == tf) {
		v = smoothstep(0.255, 0.30, e.y) * (1.0 - smoothstep(0.74, 0.79, e.y));
	} else if (t == tb) {
		v = smoothstep(0.32, 0.40, e.y) * (1.0 - smoothstep(0.70, 0.76, e.y));
	}
	return v;
}

void fragment() {
	int m = int(mat_id + 0.5);
	vec3 base = COLOR.rgb;
	vec3 mn = normalize(model_n);
	float rough = 0.7;
	float spec = 0.35;
	float metal = 0.0;
	float h = 0.0;
	float glow = 0.0;
	vec3 col = base;
	vec4 big = tri(rest_pos, mn, 0.9);          // large-scale grime / wear
	float grime = big.a;
	if (m == 1 || m == 8) {
		vec2 uv;
		bool use_atlas = true;
		if (m == 1) {
			uv = vec2((rest_pos.x - panel_proj.x) * panel_proj.z, (panel_proj.y - rest_pos.y) * panel_proj.z);
			use_atlas = mn.z > 0.6;
		} else {
			uv = UV;
		}
		vec4 d = tri(rest_pos, mn, 9.0);
		if (use_atlas) {
			vec4 a = texture(atlas, uv);
			col = a.rgb;
			glow = a.a;
		} else {
			col = base;
		}
		h = d.b * 0.00012;
		col *= 0.94 + 0.12 * d.b;
		rough = 0.62 - 0.1 * d.b;
		spec = 0.3;
	} else if (m == 2) {
		vec4 d = tri(rest_pos, mn, 10.0);
		float g = d.r;
		col = base * (0.88 + 0.24 * g) * (1.0 - 0.12 * grime);
		h = g * 0.00008;
		// Double row of stitches along the edge (COLOR.a = across coordinate).
		float v = COLOR.a;
		float along = rest_pos.x * 260.0;
		float dash = smoothstep(0.25, 0.4, abs(fract(along) - 0.5));
		for (int i = 0; i < 2; i++) {
			float row = i == 0 ? 0.22 : 0.78;
			float w = max(fwidth(v) * 1.2, 0.012);
			float s = (1.0 - smoothstep(w * 0.5, w, abs(v - row))) * (1.0 - dash);
			col = mix(col, vec3(0.12, 0.12, 0.12), s);
			h -= s * 0.0002;
			float groove = 1.0 - smoothstep(0.0, w * 1.5, abs(v - row));
			col *= 1.0 - 0.25 * groove;
		}
		rough = 0.55 - 0.15 * g;
		spec = 0.4;
	} else if (m == 3) {
		vec4 d = tri(rest_pos, mn, 7.0);
		col = base * (0.7 + 0.55 * d.g);
		h = d.g * 0.0004;
		rough = 0.92;
		spec = 0.15;
		col *= 1.0 - 0.18 * grime;
	} else if (m == 4) {
		vec4 d = tri(rest_pos, mn, 11.0);
		col = base * (0.75 + 0.45 * d.b) * (1.0 - 0.25 * grime);
		h = d.b * 0.0006;
		rough = 0.97;
		spec = 0.1;
	} else if (m == 5 || m == 9) {
		vec4 d = tri(rest_pos, mn, m == 9 ? 5.0 : 6.0);
		float g = m == 9 ? d.g : d.r;
		col = base * (0.9 + 0.18 * g) * (1.0 - 0.05 * grime);
		h = g * (m == 9 ? 0.00025 : 0.00018);
		rough = m == 9 ? 0.9 : 0.6;
		spec = m == 9 ? 0.15 : 0.3;
	} else if (m == 6) {
		vec4 d = tri(rest_pos, mn, 6.0);
		col = base * (0.9 + 0.1 * d.b);
		metal = 0.85;
		rough = 0.22 + 0.15 * d.a;
		spec = 0.6;
	} else if (m == 7) {
		vec4 d = tri(rest_pos, mn, 10.0);
		col = base * (0.85 + 0.3 * d.b);
		h = d.b * 0.0002;
		rough = 0.85;
		spec = 0.2;
	} else {
		vec4 d = tri(rest_pos, mn, 9.0);
		col = base * (0.93 + 0.14 * d.b) * (1.0 - 0.1 * grime);
		h = d.b * 0.00012;
		rough = 0.6 - 0.08 * d.b;
		spec = 0.3;
	}
	// Low-lying surfaces collect dirt / get less light (cheap baked AO stand-in), and the
	// panel is shaded under the glare shield lip and towards the floor.
	float low = smoothstep(-0.05, -0.6, rest_pos.y);
	col *= 1.0 - 0.25 * low;
	float near_panel = 1.0 - smoothstep(-1.10, -1.06, rest_pos.z);
	// (the lip shadow only on faces looking aft, not on the glare shield's top)
	col *= 1.0 - near_panel * (0.55 * smoothstep(0.17, 0.245, rest_pos.y) * smoothstep(0.3, 0.7, mn.z)
		+ 0.25 * smoothstep(-0.12, -0.27, rest_pos.y));
	// Glare-shield flood light at night (warm white, panel area only).
	float flood = near_panel * (1.0 - cabin_light) * 0.35 * smoothstep(-0.3, 0.2, rest_pos.y);
	NORMAL = bump(NORMAL, VERTEX, h);
	// Ambient (sky) light from the renderer is mostly occluded (strong in Forward+, weak in
	// Compatibility, and SSAO only darkens it further); sky_fill below replaces it evenly.
	float ao = mix(0.4, 0.9, smoothstep(-0.45, 0.45, rest_pos.y));
	ao *= (1.0 - 0.4 * near_panel) * ambient_keep;
	AO = ao;
	AO_LIGHT_AFFECT = 0.0;
	// Share of the sky a surface sees through the windows: more high up and facing up / aft,
	// less low down and on the panel under the glare shield.
	float sky_view = mix(0.55, 1.0, smoothstep(-0.45, 0.45, rest_pos.y)) * (1.0 - 0.15 * near_panel)
		* (0.8 + 0.2 * mn.y + 0.1 * mn.z);
	sun_vis = cabin_sun(rest_pos, normalize(sun_model));
	spec_f0 = 0.16 * spec * spec;
	ALBEDO = col;
	ROUGHNESS = rough;
	SPECULAR = spec;
	METALLIC = metal;
	float back = mix(0.35, 1.6, 1.0 - cabin_light);
	EMISSION = col * sky_fill * sky_view * (1.0 - 0.6 * metal) + col * glow * back
		+ col * vec3(1.0, 0.85, 0.7) * flood;
}

// Direct light with the analytic window test for the sun (other lights use their own
// attenuation). Lambert diffuse + GGX / Schlick specular, like the built-in model.
void light() {
	float vis = LIGHT_IS_DIRECTIONAL ? sun_vis : ATTENUATION;
	float ndl = clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
	if (vis * ndl > 0.0) {
		DIFFUSE_LIGHT += LIGHT_COLOR * (vis * ndl / PI);
		vec3 hv = normalize(VIEW + LIGHT);
		float ndh = clamp(dot(NORMAL, hv), 0.0, 1.0);
		float ndv = clamp(dot(NORMAL, VIEW), 1e-3, 1.0);
		float a = max(ROUGHNESS * ROUGHNESS, 0.002);
		float a2 = a * a;
		float dd = ndh * ndh * (a2 - 1.0) + 1.0;
		float dist = a2 / (PI * dd * dd);
		float k = a * 0.5;
		float g = 0.25 / ((ndl * (1.0 - k) + k) * (ndv * (1.0 - k) + k));
		vec3 f0 = mix(vec3(spec_f0), ALBEDO, METALLIC);
		vec3 fr = f0 + (1.0 - f0) * pow(1.0 - clamp(dot(VIEW, hv), 0.0, 1.0), 5.0);
		SPECULAR_LIGHT += LIGHT_COLOR * (vis * ndl * dist * g) * fr;
	}
}
