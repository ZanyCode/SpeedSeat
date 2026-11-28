// Far vegetation impostors: one low-poly mesh holding a tree blob (UV.x = 0) and a palm
// star (UV.x = 1); INSTANCE_CUSTOM.w picks the part, the other collapses. Instances
// closer than the near range of their type (the detailed MultiMesh is shown there) or
// beyond far_range collapse as well.
shader_type spatial;
render_mode cull_disabled;

uniform vec3 cam_pos = vec3(0.0);
uniform float tree_near = 450.0;
uniform float palm_near = 700.0;
uniform float far_range = 6000.0;
uniform vec3 leaf_a : source_color = vec3(0.10, 0.27, 0.05);
uniform vec3 leaf_b : source_color = vec3(0.20, 0.36, 0.07);
uniform vec3 leaf_c : source_color = vec3(0.07, 0.22, 0.08);
uniform vec3 bloom : source_color = vec3(0.92, 0.28, 0.08);
uniform vec3 palm_leaf : source_color = vec3(0.32, 0.50, 0.15);

varying float v_var;
varying float v_palm;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	float d = distance(origin, cam_pos);
	float is_palm = INSTANCE_CUSTOM.w;
	v_var = INSTANCE_CUSTOM.x;
	v_palm = is_palm;
	float near_r = is_palm > 0.5 ? palm_near : tree_near;
	if (abs(UV.x - is_palm) > 0.5 || d < near_r - 5.0 || d > far_range) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
	vec3 c = COLOR.rgb;
	vec3 leaf;
	if (v_palm > 0.5) {
		leaf = palm_leaf;
	} else {
		leaf = mix(leaf_a, leaf_b, smoothstep(0.0, 0.6, v_var));
		leaf = mix(leaf, leaf_c, smoothstep(0.6, 0.95, v_var));
		if (v_var > 0.978) {
			leaf = mix(leaf, bloom, 0.6);
		}
	}
	// COLOR.g flags foliage (1) vs trunk (0); COLOR.r is the baked shading.
	ALBEDO = mix(vec3(0.25, 0.2, 0.15), leaf, c.g) * (0.25 + 0.85 * c.r);
	ROUGHNESS = 0.9;
	SPECULAR = 0.2;
}
