// Cockpit furniture (panel, seats, trim, yokes): vertex-colour albedo, normally lit, plus a
// soft "bounce" fill so the cabin never drops to pure black in the shade of the roof.
// cabin_light follows the sun (set by cessna_model.gd), so the fill fades at night.
shader_type spatial;
render_mode specular_schlick_ggx;

uniform float bounce = 0.32;
uniform float cabin_light = 1.0;
uniform float roughness = 0.72;

void fragment() {
	vec3 c = COLOR.rgb;
	float facing = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	ALBEDO = c;
	ROUGHNESS = roughness;
	SPECULAR = 0.35;
	EMISSION = c * bounce * cabin_light * (0.55 + 0.45 * facing);
}
