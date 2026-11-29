// Cockpit furniture: vertex-colour base tinted by a material id (UV2.x) with procedural surface
// detail from a tileable texture (cabin_detail.png: R leather, G fabric, B plastic stipple,
// A grime), sampled tri-planar in rest model space (UV = (z, y), UV2.y = x of the rest pose).
// The instrument panel face samples cockpit_atlas.png by planar projection of (x, y); placards
// use explicit UVs into the same atlas. A soft "bounce" fill keeps the cabin from dropping to
// black in the roof shade; cabin_light follows the sun (set by cessna_model.gd).
// Material ids (keep in sync with model_cockpit.gd M_*):
//   0 plastic   1 panel (atlas projection)   2 leather (COLOR.a = stitch coordinate)
//   3 fabric    4 carpet    5 vinyl trim    6 metal / chrome    7 rubber
//   8 atlas decal (explicit UV)   9 headliner
shader_type spatial;
render_mode specular_schlick_ggx;

uniform sampler2D detail : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float bounce = 0.30;
uniform float cabin_light = 1.0;
// Share of the sky ambient that reaches the cabin (set per renderer by cessna_model.gd: the
// Forward+ sky ambient / reflections are much stronger than in Compatibility).
uniform float ambient_keep = 1.0;
// Panel projection: atlas uv = ((x - x0) * k, (y0 - y) * k) with k = px_per_m / 2048.
uniform vec3 panel_proj = vec3(-0.56, 0.30, 0.87890625);

varying vec3 rest_pos;
varying vec3 model_n;
varying flat float mat_id;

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
	col *= 1.0 - near_panel * (0.55 * smoothstep(0.17, 0.245, rest_pos.y) + 0.25 * smoothstep(-0.12, -0.27, rest_pos.y));
	// Glare-shield flood light at night (warm white, panel area only).
	float flood = near_panel * (1.0 - cabin_light) * 0.35 * smoothstep(-0.3, 0.2, rest_pos.y);
	NORMAL = bump(NORMAL, VERTEX, h);
	// The cabin roof and walls hide most of the sky: occlude the ambient (sky) light so the
	// interior does not glow in renderers with strong ambient; the bounce fill below replaces
	// it in a controlled way. Higher parts near the windows see more sky.
	float ao = mix(0.4, 0.9, smoothstep(-0.45, 0.45, rest_pos.y));
	ao *= (1.0 - 0.4 * near_panel) * ambient_keep;
	AO = ao;
	AO_LIGHT_AFFECT = 0.0;
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	ALBEDO = col;
	ROUGHNESS = rough;
	SPECULAR = spec;
	METALLIC = metal;
	float back = mix(0.35, 1.6, 1.0 - cabin_light);
	EMISSION = col * bounce * ambient_keep * cabin_light * (0.55 + 0.45 * facing) * (1.0 - 0.6 * metal) + col * glow * back
		+ col * vec3(1.0, 0.85, 0.7) * flood;
}
