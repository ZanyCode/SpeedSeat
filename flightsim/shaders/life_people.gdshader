// Stylised people (beach, bar, swimmers, airport crew) in ONE MultiMesh.
// Mesh: figure standing at the origin facing -Z, ~1.75 m. UV2.x = colour slot
// (0 skin, 1 top, 2 bottom, 3 hair, 4 keep vertex colour, 5 hat, 6 long hair, 7 skirt;
// 5..7 are optional parts shown per person from the colour seed), UV2.y = 1 right arm,
// 2 left arm, 3 right leg, 4 left leg.
// INSTANCE_CUSTOM = (pose: 0 stand, 1 lie, 2 swim, 3 sit; colour seed 0..1; phase 0..1;
// eagerness 0..1 = waves even without an aircraft nearby).
// When the aircraft passes low and close (plane_pos) people turn towards it and wave.
shader_type spatial;
render_mode cull_back;

uniform vec3 plane_pos = vec3(0.0, -10000.0, 0.0);
uniform float lights = 0.0;

varying float v_slot;
varying float v_seed;

const vec3 SKIN[4] = vec3[4](vec3(0.96, 0.78, 0.64), vec3(0.78, 0.56, 0.40), vec3(0.55, 0.36, 0.24), vec3(0.36, 0.24, 0.17));
const vec3 TOP[8] = vec3[8](vec3(0.95, 0.25, 0.22), vec3(0.98, 0.85, 0.20), vec3(0.20, 0.60, 0.95), vec3(0.97, 0.97, 0.95),
	vec3(0.95, 0.45, 0.70), vec3(0.25, 0.80, 0.55), vec3(1.0, 0.55, 0.15), vec3(0.55, 0.35, 0.85));
const vec3 BOTTOM[6] = vec3[6](vec3(0.15, 0.25, 0.55), vec3(0.90, 0.88, 0.80), vec3(0.15, 0.15, 0.17), vec3(0.20, 0.55, 0.65),
	vec3(0.85, 0.30, 0.25), vec3(0.55, 0.45, 0.30));
const vec3 HAIR[4] = vec3[4](vec3(0.10, 0.07, 0.05), vec3(0.35, 0.22, 0.12), vec3(0.85, 0.70, 0.40), vec3(0.20, 0.12, 0.08));

mat3 rot_y(float a) {
	float c = cos(a);
	float s = sin(a);
	return mat3(vec3(c, 0.0, -s), vec3(0.0, 1.0, 0.0), vec3(s, 0.0, c));
}

mat3 rot_x(float a) {
	float c = cos(a);
	float s = sin(a);
	return mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, c, s), vec3(0.0, -s, c));
}

mat3 rot_z(float a) {
	float c = cos(a);
	float s = sin(a);
	return mat3(vec3(c, s, 0.0), vec3(-s, c, 0.0), vec3(0.0, 0.0, 1.0));
}

void vertex() {
	vec4 cu = INSTANCE_CUSTOM;
	float pose = cu.x;
	float ph = cu.z * 6.2832;
	vec3 origin = MODEL_MATRIX[3].xyz;
	vec3 to_plane = plane_pos - origin;
	float d = length(to_plane.xz);
	float att = (1.0 - smoothstep(260.0, 480.0, d)) * (1.0 - smoothstep(160.0, 260.0, to_plane.y));
	float wave = max(att, cu.w);
	if (pose > 0.5 && pose < 1.5) {
		wave = 0.0;  // sunbathers are too relaxed
	}
	vec3 v = VERTEX;
	vec3 n = NORMAL;
	// Optional parts: hat, long hair, skirt / dress.
	float slot = UV2.x;
	float seed = cu.y;
	bool show = true;
	if (slot > 4.5 && slot < 5.5) {
		show = fract(seed * 13.1) < 0.3;
	} else if (slot > 5.5 && slot < 6.5) {
		show = fract(seed * 5.3) < 0.45;
	} else if (slot > 6.5) {
		show = fract(seed * 9.7) < 0.25 && pose < 1.5;
	}
	if (!show) {
		v = vec3(0.0, 1.0, 0.0);
	}
	// Legs: rotate about the hip (sitting: forward, swimming: kicking).
	float limb = UV2.y;
	if (limb > 2.5) {
		float side = limb < 3.5 ? -1.0 : 1.0;
		float ang = 0.0;
		if (pose > 2.5) {
			ang = 1.45;
		} else if (pose > 1.5) {
			ang = sin(TIME * 4.0 + ph + side * 1.5) * 0.35;
		} else if (pose < 0.5) {
			ang = sin(ph * 3.0 + side) * 0.06;
		}
		vec3 hip = vec3(0.095 * side, 0.95, 0.0);
		mat3 r = rot_x(ang);
		v = hip + r * (v - hip);
		n = r * n;
	}
	// Arms: rotate about the shoulder; idle arms hang, waving arms swing overhead.
	float arm = UV2.y;
	if (arm > 0.5 && arm < 2.5) {
		float side = arm < 1.5 ? 1.0 : -1.0;
		float base_ang = 0.08 + fract(cu.y * 17.3) * 0.22 + sin(TIME * 1.3 + ph) * 0.04;
		float wave_ang = 2.55 + sin(TIME * 9.0 + ph + side) * 0.38;
		if (pose > 2.5) {
			base_ang = 0.5;  // seated: hands on the bar
		}
		float ang = mix(base_ang, wave_ang, wave) * side;
		// one-armed wavers: the left arm only joins in for very eager people
		if (side < 0.0) {
			ang = mix(-base_ang, -wave_ang, wave * step(0.5, max(cu.w, att * step(0.5, fract(cu.z * 7.0)))));
		}
		vec3 pivot = vec3(0.2 * side, 1.43, 0.0);
		mat3 r = rot_z(ang);
		v = pivot + r * (v - pivot);
		n = r * n;
	}
	// Turn towards the aircraft (standing / swimming people).
	if (att > 0.01 && (pose < 0.5 || (pose > 1.5 && pose < 2.5))) {
		vec3 lp = transpose(mat3(MODEL_MATRIX)) * to_plane;
		float target = atan(-lp.x, -lp.z);
		mat3 r = rot_y(target * att);
		v = r * v;
		n = r * n;
	}
	if (pose > 0.5 && pose < 1.5) {
		// Lying on the back, head towards -Z.
		v = vec3(-v.x, -v.z + 0.12, -v.y);
		n = vec3(-n.x, -n.z, -n.y);
	} else if (pose > 1.5 && pose < 2.5) {
		v.y -= 1.45 - sin(TIME * 1.6 + ph) * 0.07;
	} else if (pose > 2.5) {
		v.y -= 0.42;
	} else {
		v.y += abs(sin(TIME * 4.5 + ph)) * 0.06 * wave;  // excited little hops
	}
	VERTEX = v;
	NORMAL = n;
	v_slot = UV2.x;
	v_seed = cu.y;
}

void fragment() {
	int slot = int(v_slot + 0.5);
	float s = v_seed;
	vec3 c;
	if (slot == 0) {
		c = SKIN[int(fract(s * 3.7) * 3.99)];
	} else if (slot == 1) {
		c = TOP[int(fract(s * 7.3) * 7.99)];
	} else if (slot == 2) {
		c = BOTTOM[int(fract(s * 5.1) * 5.99)];
	} else if (slot == 3 || slot == 6) {
		c = HAIR[int(fract(s * 11.3) * 3.99)];
	} else if (slot == 7) {
		c = TOP[int(fract(s * 7.3) * 7.99)];
	} else {
		c = COLOR.rgb;
	}
	ALBEDO = c * c;
	ROUGHNESS = slot == 0 ? 0.55 : 0.85;
	SPECULAR = slot == 0 ? 0.4 : 0.3;
	RIM = 0.25;
	RIM_TINT = 0.5;
}
