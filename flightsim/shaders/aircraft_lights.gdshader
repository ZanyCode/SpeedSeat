// Emissive aircraft lights. COLOR.rgb = lens colour, COLOR.a = kind:
// 1.0 steady (nav / tail), 0.8 landing / taxi light, 0.6 strobe (double flash),
// 0.3 rotating beacon.
shader_type spatial;
render_mode unshaded, cull_back, shadows_disabled;

uniform float nav_on = 1.0;
uniform float strobe_on = 1.0;
uniform float beacon_on = 1.0;
uniform float landing_on = 1.0;
uniform float intensity = 3.0;

void fragment() {
	float kind = COLOR.a;
	float on;
	float off_level = 0.25;
	if (kind > 0.9) {
		on = nav_on;
	} else if (kind > 0.7) {
		on = landing_on;
		// Reflector look when off: bright rim, darker centre.
		float ndv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
		off_level = mix(0.85, 0.35, ndv);
	} else if (kind > 0.45) {
		float t = mod(TIME, 1.2);
		on = strobe_on * ((t < 0.05 || (t > 0.14 && t < 0.19)) ? 1.0 : 0.0);
	} else {
		float t = mod(TIME, 1.0);
		on = beacon_on * exp(-pow((t - 0.15) / 0.08, 2.0));
	}
	ALBEDO = COLOR.rgb * mix(off_level, intensity, on);
}
