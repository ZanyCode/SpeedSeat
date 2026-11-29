// Cabin windows: thin tinted acrylic with a fresnel sky reflection, a faint ghost of the dark
// glare shield at the bottom of the windscreen, and dust / smudges / fine scratches that
// light up when the sun shines through them. Drawn from both sides (inside view too).
// UV = rest (z, y), UV2.y = rest x (see model_mesh_builder.gd).
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, specular_schlick_ggx, shadows_disabled;

uniform sampler2D detail : filter_linear_mipmap, repeat_enable;
uniform vec4 tint : source_color = vec4(0.20, 0.27, 0.30, 1.0);
uniform vec3 sky_reflect = vec3(0.55, 0.66, 0.78);

varying vec3 rest_pos;

void vertex() {
	rest_pos = vec3(UV2.y, UV.y, UV.x);
}

void fragment() {
	float ndv = abs(dot(NORMAL, VIEW));
	float fres = 0.04 + 0.96 * pow(clamp(1.0 - ndv, 0.0, 1.0), 5.0);   // clamp: ndv can exceed 1 by a rounding error (NaN pixel)
	vec4 d = texture(detail, rest_pos.zy * 0.7 + rest_pos.x * 0.37);
	vec4 f = texture(detail, rest_pos.zy * 2.3 + vec2(rest_pos.x * 1.7, 0.0));
	// Dust settles towards the lower edges; smudges are low-frequency blotches.
	float lower = smoothstep(0.55, 0.25, rest_pos.y);
	float dust = clamp(d.r * 0.6 + lower * 0.5 - 0.35, 0.0, 1.0) * 0.5;
	float smudge = smoothstep(0.55, 0.85, d.g) * 0.35;
	float scratch = f.a * 0.3;
	// Ghost of the glare shield at the bottom of the windscreen (seen from inside).
	float ws = (1.0 - smoothstep(-1.25, -0.95, rest_pos.z)) * smoothstep(0.42, 0.30, rest_pos.y);
	float ghost = FRONT_FACING ? 0.0 : ws * 0.10;
	float a = 0.10 + fres * 0.55 + dust * 0.12 + smudge * 0.06 + scratch * 0.05 + ghost;
	ALBEDO = mix(tint.rgb, vec3(0.75, 0.73, 0.68), clamp(dust + smudge + scratch, 0.0, 1.0));
	ALBEDO = mix(ALBEDO, vec3(0.04), ghost * 4.0);
	ROUGHNESS = 0.1 + 0.4 * (dust + smudge);   // >= 0.1: lower values overflow the sun glint (black-centred bloom)
	SPECULAR = 0.7;
	EMISSION = sky_reflect * fres * 0.35;
	ALPHA = clamp(a, 0.0, 0.9);
}
