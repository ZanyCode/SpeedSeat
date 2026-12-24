// Animated creatures of the Life module, vertex-coloured (COLOR.a = roughness).
// mode 0: sea turtle  - UV2.x = 1 front / 2 rear flipper, UV2.y = flex weight, UV2.x sign
//                       of VERTEX.x gives the side.
// mode 1: whale       - UV2.y = tail weight (fluke beats up and down).
// mode 2: dolphins    - MultiMesh; INSTANCE_CUSTOM = (circle radius, angular speed, phase,
//                       jump offset); instance origin = pod centre on the water.
// mode 3: tentacles   - MultiMesh of tentacles; UV2.y = height fraction along the tentacle.
shader_type spatial;
render_mode cull_back;

uniform int mode = 0;
uniform float fade_end = 4000.0;

void vertex() {
	vec3 v = VERTEX;
	vec3 n = NORMAL;
	float w = UV2.y;
	if (mode == 0) {
		float side = sign(v.x);
		float rear = step(1.5, UV2.x);
		float f = sin(TIME * 1.1 + rear * 1.6);
		v.y += f * w * 1.6 * (1.0 - rear * 0.5);
		v.z += cos(TIME * 1.1 + rear * 1.6) * w * 1.0;
		v.x += side * abs(f) * w * 0.3;
	} else if (mode == 1) {
		v.y += sin(TIME * 0.9) * w * w * 1.6;
	} else if (mode == 2) {
		vec4 cu = INSTANCE_CUSTOM;
		float s = length(MODEL_MATRIX[0].xyz);
		float a = cu.z + TIME * cu.y;
		float r = cu.x;
		vec3 fwd = normalize(vec3(-sin(a), 0.0, cos(a)) * sign(cu.y));
		vec3 right = normalize(cross(fwd, vec3(0.0, 1.0, 0.0)));
		float speed = abs(cu.y) * r;
		// Jump: 1.3 s in the air every ~7 s; otherwise cruising just under the surface.
		float period = 5.0;
		float c = fract(TIME / period + cu.w);
		float jt = 1.3;
		float tj = c * period;
		float y;
		float vy;
		if (tj < jt) {
			float g = 9.0;
			float v0 = g * jt * 0.5;
			y = -0.7 + v0 * tj - 0.5 * g * tj * tj;
			vy = v0 - g * tj;
		} else {
			y = -0.75 + 0.25 * sin(tj * 1.3);  // dorsal fin cuts the surface
			vy = 0.3 * cos(tj * 1.3);
			if (tj < jt + 0.6) {
				y = mix(-0.7, y, (tj - jt) / 0.6);
			}
		}
		float pitch = atan(vy, speed);
		vec3 f2 = normalize(fwd * cos(pitch) + vec3(0.0, sin(pitch), 0.0));
		vec3 up = cross(right, f2);
		v.y += sin(TIME * 6.0 + cu.z) * w * 0.25;
		mat3 m = mat3(right, up, -f2);
		vec3 off = vec3(cos(a) * r, y, sin(a) * r);
		v = m * v + off / s;
		n = m * n;
	} else if (mode == 3) {
		float id = float(INSTANCE_ID);
		float t = TIME;
		v.x += (sin(t * 0.8 + id * 1.7 + w * 2.2) * 0.13 + sin(t * 1.9 + id) * 0.03) * w * w;
		v.z += cos(t * 0.6 + id * 2.3 + w * 1.5) * 0.09 * w * w;
		v.y += sin(t * 0.5 + id * 0.9) * 0.05 * w;
	}
	VERTEX = v;
	NORMAL = n;
	vec3 wp = (MODEL_MATRIX * vec4(v, 1.0)).xyz;
	if (distance(wp, CAMERA_POSITION_WORLD) > fade_end) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
	vec3 c = COLOR.rgb;
	ALBEDO = c * c;
	ROUGHNESS = clamp(COLOR.a, 0.05, 1.0);
	// Matte skins get less specular, so Forward+ and Compatibility look alike.
	SPECULAR = mix(0.5, 0.25, smoothstep(0.3, 0.7, COLOR.a));
}
