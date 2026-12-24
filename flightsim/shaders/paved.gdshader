// Runway / taxiway / apron surface. Markings come from a world-aligned mask texture
// (R = white paint, G = yellow paint, B = concrete instead of asphalt) painted in code.
// The surface is pushed slightly towards the camera in view space (a "polygon offset"
// that keeps the screen position) so it never z-fights with the terrain under it.
shader_type spatial;
render_mode cull_back, skip_vertex_transform;

uniform sampler2D mask_tex : filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D detail_tex : filter_linear_mipmap, repeat_enable;
// CC0 photo textures (Poly Haven asphalt_02 / concrete_floor_02), normalised to a neutral
// mean (0.46) so asphalt_color / concrete_color keep controlling the overall tone.
uniform sampler2D asphalt_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 mask_rect;          // x0, z0, size x, size z
uniform vec3 runway_center = vec3(0.0, 4.0, 500.0);
uniform float runway_half_length = 550.0;
uniform vec3 asphalt_color : source_color = vec3(0.20, 0.20, 0.21);
uniform vec3 concrete_color : source_color = vec3(0.62, 0.61, 0.57);
uniform vec3 white_paint : source_color = vec3(0.92, 0.92, 0.90);
uniform vec3 yellow_paint : source_color = vec3(0.95, 0.72, 0.12);
uniform float depth_pull = 0.0012;

varying vec3 v_world;
varying vec3 v_wn;

void vertex() {
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX *= 1.0 - depth_pull;
	NORMAL = normalize((MODELVIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 p = v_world.xz;
	vec3 m = texture(mask_tex, (p - mask_rect.xy) / mask_rect.zw).rgb;
	float n1 = texture(detail_tex, p / 3.7).r;
	float n2 = texture(detail_tex, p / 41.0).b;
	float n3 = texture(detail_tex, p / 0.9).g;

	vec2 ua = p / 3.1;
	vec2 ub = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * p / 7.3;
	float mk = smoothstep(0.3, 0.7, texture(detail_tex, p / 29.0).b);
	vec3 ta = mix(texture(asphalt_tex, ua).rgb, texture(asphalt_tex, ub).rgb, mk);
	vec3 tc = texture(concrete_tex, p / 4.0).rgb;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	// The photos are normalised to a mean of 0.46 in sRGB. Forward+ decodes source_color
	// to linear (mean ~0.18), Compatibility hands the sRGB values through: re-encode so
	// both renderers get the same 0.46-relative detail (see terrain.gdshader).
	ta = pow(max(ta, vec3(0.0)), vec3(1.0 / 2.2));
	tc = pow(max(tc, vec3(0.0)), vec3(1.0 / 2.2));
#endif
	ta /= 0.46;
	tc /= 0.46;
	vec3 asphalt = asphalt_color * ta * (0.85 + 0.22 * n2) * (0.96 + 0.08 * n3);
	// Tyre marks in the touchdown zones, along the centreline.
	float along = abs(p.x - runway_center.x);
	float tdz = smoothstep(runway_half_length - 60.0, runway_half_length - 120.0, along)
			* smoothstep(runway_half_length - 450.0, runway_half_length - 220.0, along);
	float lateral = 1.0 - smoothstep(1.5, 5.5, abs(p.y - runway_center.z));
	float streak = texture(detail_tex, vec2(p.x / 60.0, p.y / 0.6)).r;
	asphalt *= 1.0 - 0.45 * tdz * lateral * smoothstep(0.35, 0.75, streak);

	// Concrete slabs with joints every 5 m.
	vec2 joint = abs(fract(p / 5.0) - 0.5);
	float joints = smoothstep(0.485, 0.497, max(joint.x, joint.y));
	vec3 concrete = concrete_color * tc * (0.9 + 0.16 * n2) * (1.0 - 0.25 * joints);

	vec3 col = mix(asphalt, concrete, m.b);
	float worn = 0.75 + 0.25 * n1;
	col = mix(col, white_paint, m.r * worn);
	col = mix(col, yellow_paint, m.g * worn);
	ALBEDO = col;
	vec3 na = texture(asphalt_nrm, ua).xyz * 2.0 - 1.0;
	vec3 nc = texture(concrete_nrm, p / 4.0).xyz * 2.0 - 1.0;
	vec3 nt = mix(na, nc, m.b) * (1.0 - 0.7 * max(m.r, m.g));
	float fade_n = 1.0 - smoothstep(60.0, 250.0, length(v_world - CAMERA_POSITION_WORLD));
	vec3 wn = normalize(v_wn + vec3(nt.x, 0.0, -nt.y) * 0.8 * fade_n);
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);
	ROUGHNESS = mix(0.9, 0.75, m.r + m.g);
	SPECULAR = 0.3;
}
