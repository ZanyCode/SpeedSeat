// Glossy aircraft paint with procedural livery (two-tone stripe, fin swoosh, registration).
// UV  = rest (z, y) in body metres, UV2 = (livery flag, rest x). Back faces are drawn as the
// cabin interior lining, so the fuselage shell doubles as the cockpit walls.
shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;

uniform vec4 stripe_main : source_color = vec4(0.04, 0.14, 0.40, 1.0);
uniform vec4 stripe_accent : source_color = vec4(0.0, 0.58, 0.60, 1.0);
uniform vec4 interior_color : source_color = vec4(0.62, 0.57, 0.50, 1.0);
uniform float interior_bounce = 0.30;
uniform float cabin_light = 1.0;
uniform sampler2D reg_tex : hint_default_black, filter_linear_mipmap, repeat_disable;
// Registration box on the rear fuselage: z0, z1, y0, y1 (body metres).
uniform vec4 reg_rect = vec4(2.35, 3.85, 0.0, 0.29);

varying vec2 liv;
varying vec2 lflag;

void vertex() {
	liv = UV;
	lflag = UV2;
}

float band(float v, float a, float b) {
	float w = max(fwidth(v), 1e-4);
	return smoothstep(a - w, a + w, v) * (1.0 - smoothstep(b - w, b + w, v));
}

void fragment() {
	vec3 col = COLOR.rgb;
	float rough = 0.3;
	float spec = 0.55;
	if (FRONT_FACING) {
		float z = liv.x;
		float y = liv.y;
		if (lflag.x > 0.5 && lflag.x < 1.5) {
			// Fuselage: main stripe along the cabin, sweeping up towards the tail.
			float yc = -0.13 + 0.36 * smoothstep(3.5, 5.4, z);
			col = mix(col, stripe_main.rgb, band(y, yc - 0.075, yc + 0.075));
			col = mix(col, stripe_accent.rgb, band(y, yc - 0.125, yc - 0.098));
			vec2 ruv = vec2((z - reg_rect.x) / (reg_rect.y - reg_rect.x),
					(reg_rect.w - y) / (reg_rect.w - reg_rect.z));
			if (lflag.y > 0.0) {
				ruv.x = 1.0 - ruv.x;
			}
			if (ruv.x > 0.0 && ruv.x < 1.0 && ruv.y > 0.0 && ruv.y < 1.0) {
				col = mix(col, stripe_main.rgb, texture(reg_tex, ruv).r);
			}
		} else if (lflag.x > 1.5 && lflag.x < 2.5) {
			// Fin / rudder swoosh.
			float q = y - 0.55 * (z - 5.0);
			col = mix(col, stripe_main.rgb, band(q, 0.80, 1.02));
			col = mix(col, stripe_accent.rgb, band(q, 1.06, 1.11));
		}
	} else {
		// Cabin lining (back faces): lit like the rest of the cabin so sunlight through the
		// windows paints patches, plus a soft bounce fill. Warm beige headliner fading to a
		// darker grey-brown lower wall, so pillars and walls read as shapes, not flat slabs.
		float facing = clamp(abs(dot(NORMAL, VIEW)), 0.0, 1.0);
		float hgt = smoothstep(-0.45, 0.75, liv.y);
		col = interior_color.rgb * mix(0.45, 1.0, hgt);
		EMISSION = col * interior_bounce * cabin_light * (0.45 + 0.55 * facing);
		rough = 0.85;
		spec = 0.15;
	}
	ALBEDO = col;
	ROUGHNESS = rough;
	SPECULAR = spec;
}
