// Near-LOD coconut palm (MultiMesh). Alpha-scissored frond atlas, bark rings, trunk
// curvature + wind sway + frond flutter in the vertex shader. Instances farther than
// near_range from cam_pos collapse (the far impostor takes over).
// Mesh: UV2.x = height fraction (0 base .. 1 crown), UV2.y = frond flutter weight.
// INSTANCE_CUSTOM: x = colour variation, y = trunk bend, z = wind phase.
shader_type spatial;
render_mode cull_disabled, world_vertex_coords;

uniform sampler2D atlas : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 cam_pos = vec3(0.0);
uniform float near_range = 700.0;
uniform float trunk_height = 8.5;
uniform vec2 wind_dir = vec2(-1.0, 0.12);

varying float v_var;
varying float v_h;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	v_var = INSTANCE_CUSTOM.x;
	v_h = UV2.x;
	if (distance(origin, cam_pos) > near_range) {
		VERTEX = origin;
	} else {
		float scale = length(MODEL_MATRIX[1].xyz);
		float h = UV2.x;
		vec3 side = normalize(MODEL_MATRIX[0].xyz);
		VERTEX += side * INSTANCE_CUSTOM.y * h * h * trunk_height * scale * 0.32;
		float ph = INSTANCE_CUSTOM.z * 6.2831;
		float t = TIME;
		vec3 wd = normalize(vec3(wind_dir.x, 0.0, wind_dir.y));
		float sway = sin(t * 0.8 + ph) * 0.6 + sin(t * 1.9 + ph * 1.7) * 0.25;
		VERTEX += wd * (0.2 + 0.12 * sway) * h * h * scale;
		float fl = UV2.y;
		VERTEX.y += sin(t * 3.1 + ph + fl * 3.0) * 0.10 * fl * scale;
		VERTEX += wd * fl * (0.30 + 0.15 * sin(t * 2.3 + ph)) * scale;
	}
}

void fragment() {
	vec4 tex = texture(atlas, UV);
	vec3 base = COLOR.rgb * COLOR.rgb;
	vec3 col;
	if (UV.x > 0.76) {
		// Bark: leaf-scar rings along the trunk.
		float ring = smoothstep(0.35, 0.5, abs(fract(v_h * 34.0) - 0.5));
		col = base * (0.75 + 0.3 * ring);
	} else {
		col = base * tex.rgb;
		// Per-palm hue variation: lusher or more sun-bleached.
		col *= mix(vec3(0.9, 1.0, 0.85), vec3(1.15, 1.05, 0.8), v_var);
	}
	ALBEDO = col;
	ALPHA = tex.a;
	ALPHA_SCISSOR_THRESHOLD = 0.45;
	ROUGHNESS = 0.8;
	SPECULAR = 0.3;
}
