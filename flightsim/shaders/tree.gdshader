// Near-LOD broadleaf trees and bushes (MultiMesh). Vertex colours carry the base colours
// and baked canopy shading; UV2.x = height fraction (sway weight), UV2.y = 1 on foliage.
// INSTANCE_CUSTOM: x = colour variation (> 0.978 = flowering flamboyant tree),
// z = wind phase. Instances beyond near_range collapse (far impostor takes over).
shader_type spatial;
render_mode cull_back, world_vertex_coords;

uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;
uniform vec3 cam_pos = vec3(0.0);
uniform float near_range = 450.0;
uniform vec2 wind_dir = vec2(-1.0, 0.12);
uniform vec3 leaf_a : source_color = vec3(0.10, 0.27, 0.05);
uniform vec3 leaf_b : source_color = vec3(0.20, 0.36, 0.07);
uniform vec3 leaf_c : source_color = vec3(0.07, 0.22, 0.08);
uniform vec3 bloom : source_color = vec3(0.92, 0.28, 0.08);

varying float v_var;
varying float v_tint;
varying float v_leaf;
varying vec3 v_world;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	v_var = INSTANCE_CUSTOM.x;
	v_tint = INSTANCE_CUSTOM.z;
	v_leaf = UV2.y;
	if (distance(origin, cam_pos) > near_range) {
		VERTEX = origin;
	} else {
		float scale = length(MODEL_MATRIX[1].xyz);
		float ph = INSTANCE_CUSTOM.z * 6.2831;
		float h = UV2.x;
		vec3 wd = normalize(vec3(wind_dir.x, 0.0, wind_dir.y));
		VERTEX += wd * (0.12 + 0.1 * sin(TIME * 1.1 + ph)) * h * h * scale;
		VERTEX.y += sin(TIME * 2.3 + ph + VERTEX.x * 0.7) * 0.04 * h * scale;
	}
	v_world = VERTEX;
}

void fragment() {
	vec3 c = COLOR.rgb;
	vec3 base = c * c;
	if (v_leaf > 0.5) {
		vec3 leaf = mix(leaf_a, leaf_b, smoothstep(0.0, 0.6, v_var));
		leaf = mix(leaf, leaf_c, smoothstep(0.6, 0.95, v_var));
		// Second, independent tint axis: sunny yellow-green .. deep blue-green crowns.
		float tt = v_tint - 0.5;
		leaf *= vec3(1.0 + 0.55 * tt, 1.0 + 0.12 * tt, 1.0 - 0.6 * tt) * (0.9 + 0.25 * fract(v_tint * 7.31));
		if (v_var > 0.988) {
			leaf = bloom * (0.85 + 2.0 * (v_var - 0.988));
		}
		// COLOR carries the baked light/AO term for foliage.
		float n = texture(detail_tex, v_world.xz / 2.3 + v_world.y / 1.7).g;
		float n2 = texture(detail_tex, v_world.xz / 0.7 - v_world.y / 0.9).r;
		base = leaf * c.r * (0.7 + 0.45 * n) * (0.85 + 0.3 * n2);
	}
	ALBEDO = base;
	ROUGHNESS = 0.85;
	SPECULAR = 0.25;
}
