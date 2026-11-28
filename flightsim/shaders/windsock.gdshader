// Windsock fabric: vertex-coloured, flutters in the wind. The mesh streams along local
// -X from the pole (local origin); `stream` = 0 at the hoop, 1 at the tail.
shader_type spatial;
render_mode cull_disabled;

uniform float sock_length = 3.6;
uniform float wind = 0.85;  // 0 = limp, 1 = fully extended

void vertex() {
	float s = clamp(-VERTEX.x / sock_length, 0.0, 1.0);
	float t = TIME;
	// Droop with less wind, flutter growing towards the tail.
	VERTEX.y -= (1.0 - wind) * s * s * sock_length * 0.8;
	VERTEX.y += sin(t * 6.3 - s * 5.0) * 0.07 * s;
	VERTEX.z += sin(t * 4.1 - s * 4.0) * 0.16 * s * s + sin(t * 0.7) * 0.25 * s;
}

void fragment() {
	vec3 c = COLOR.rgb;
	ALBEDO = c * c;
	ROUGHNESS = 0.8;
}
