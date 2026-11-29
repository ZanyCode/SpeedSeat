// Seabirds (gulls, frigatebirds) in ONE MultiMesh, animated entirely on the GPU.
// Instance origin = centre of the bird's circling orbit, instance scale = bird size.
// INSTANCE_CUSTOM = (orbit radius m, angular speed rad/s (sign = direction), phase rad,
// kind: 0 gull, 1 frigatebird). Mesh: bird facing -Z, wings along X, UV2.y = |span| 0..1.
shader_type spatial;
render_mode cull_disabled;

uniform float fade_end = 1500.0;

varying float v_kind;

void vertex() {
	vec4 cu = INSTANCE_CUSTOM;
	float s = length(MODEL_MATRIX[0].xyz);
	float a = cu.z + TIME * cu.y;
	float r = cu.x;
	float dir = sign(cu.y);
	vec3 off = vec3(cos(a) * r, sin(a * 0.5 + cu.z * 1.7) * r * 0.05 + sin(TIME * 0.31 + cu.z) * 3.0, sin(a) * r * 0.8);
	vec3 fwd = normalize(vec3(-sin(a), 0.0, cos(a) * 0.8) * dir);
	vec3 to_c = -normalize(vec3(off.x, 0.0, off.z) + vec3(0.001));
	float w = abs(cu.y);
	vec3 up = normalize(vec3(0.0, 9.81, 0.0) + to_c * w * w * r);
	vec3 right = normalize(cross(fwd, up));
	up = cross(right, fwd);
	// Wings: mostly gliding, bursts of flapping (gulls), a slow soaring sway (frigatebirds).
	float span = UV2.y;
	float flap;
	if (cu.w < 0.5) {
		float burst = smoothstep(0.55, 0.85, sin(TIME * 0.45 + cu.z * 3.0));
		flap = sin(TIME * 10.0 + cu.z * 5.0) * 0.9 * burst + 0.12;
	} else {
		flap = sin(TIME * 0.8 + cu.z) * 0.08 + 0.05;
	}
	vec3 v = VERTEX;
	v.y += flap * span * abs(v.x) * 0.9;
	mat3 m = mat3(right, up, -fwd);
	VERTEX = m * v + off / s;
	NORMAL = m * NORMAL;
	v_kind = cu.w;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	if (distance(wp, CAMERA_POSITION_WORLD) > fade_end) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
	vec3 c = COLOR.rgb;
	c = c * c;
	if (v_kind > 0.5) {
		c = mix(vec3(0.025, 0.025, 0.03), vec3(0.6, 0.05, 0.04), step(0.9, COLOR.r) * step(COLOR.g, 0.3));
	}
	ALBEDO = c;
	ROUGHNESS = 0.8;
	BACKLIGHT = vec3(0.3);
}
