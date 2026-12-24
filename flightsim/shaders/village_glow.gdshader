// Village night lights, additive (invisible by day). Two meshes share this shader:
//  * sprites (is_pool = false): a MultiMesh of a 2 x 2 QuadMesh, one camera-facing glow per
//    instance: lit windows, porch and street lamps. Instance COLOR = light colour (sRGB).
//    INSTANCE_CUSTOM: x = radius (m), y = minimum radius in screen pixels (so the village
//    reads as a cluster of warm lights from 300 m+ instead of single-pixel dots),
//    z = facing yaw atan(n.z, n.x) of a window (< -9 = all round), w = gain.
//  * pools (is_pool = true): quads lying on the ground under the lamps or standing in front
//    of the church walls; COLOR = colour (a = gain), UV.xy in -1..1 from the light's foot.
// `lights` (0 day .. 1 night) is set by village.gd from the hour, as for the window glass.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled, skip_vertex_transform;

uniform float lights : hint_range(0.0, 1.0) = 0.0;
// 3D render height in pixels, set by village.gd (VIEWPORT_SIZE is not reliable in the
// vertex stage on gl_compatibility).
uniform float viewport_h = 900.0;
uniform bool is_pool = false;

varying vec3 v_col;
varying float v_int;
varying float v_far;

void vertex() {
	vec3 col = COLOR.rgb;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	// Colours are sRGB values; Forward+ shades in linear space.
	col = pow(col, vec3(2.2));
#endif
	float on = smoothstep(0.12, 0.55, lights);
	if (is_pool) {
		vec3 vc = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
		float d = length(vc);
		// Towards the camera so the pool wins over the coarse terrain it lies on.
		VERTEX = vc + normalize(-vc) * (0.004 * d + 0.12);
		// POSITION is written in the sprite branch, so it has to be written here too.
		POSITION = PROJECTION_MATRIX * vec4(VERTEX, 1.0);
		NORMAL = vec3(0.0, 0.0, 1.0);
		v_col = col;
		v_int = on * COLOR.a * exp(-d / 2500.0);
		v_far = 0.0;
	} else {
		vec3 center = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
		vec3 to_cam = CAMERA_POSITION_WORLD - center;
		float dist = max(length(to_cam), 0.1);
		float inten = INSTANCE_CUSTOM.w * on;
		// Windows only shine out of their own wall.
		if (INSTANCE_CUSTOM.z > -9.0) {
			vec2 f = vec2(cos(INSTANCE_CUSTOM.z), sin(INSTANCE_CUSTOM.z));
			inten *= smoothstep(-0.1, 0.3, dot(normalize(to_cam.xz + vec2(1e-4)), f));
		}
		// Up close the lit glass and lamp boxes carry the look; the sprites take over with
		// distance, and keep their brightness far out (fog off: additive fog would brighten).
		inten *= mix(0.35, 1.0, smoothstep(25.0, 160.0, dist)) * exp(-dist / 7000.0);
		vec3 vc = (VIEW_MATRIX * vec4(center, 1.0)).xyz;
		vc += normalize(-vc) * (0.002 * dist + 0.3);
		vec4 clip = PROJECTION_MATRIX * vec4(vc, 1.0);
		// abs(): also right for cameras with a flipped projection (as in airport_lights).
		float real_ndc = INSTANCE_CUSTOM.x * abs(PROJECTION_MATRIX[1][1]) / max(abs(clip.w), 0.01);
		float ndc = max(real_ndc, INSTANCE_CUSTOM.y * 2.0 / max(viewport_h, 1.0));
		vec2 aspect = vec2(abs(PROJECTION_MATRIX[0][0] / PROJECTION_MATRIX[1][1]), 1.0);
		POSITION = clip + vec4(VERTEX.xy * aspect * ndc * clip.w, 0.0, 0.0);
		VERTEX = vc;
		NORMAL = vec3(0.0, 0.0, 1.0);
		// Held at its minimum pixel size: a fuller dot, a little less energy per pixel.
		inten *= clamp(real_ndc / ndc * 4.0, 0.7, 1.0);
		v_col = col;
		v_int = inten;
		v_far = clamp(1.0 - real_ndc / ndc, 0.0, 1.0);
	}
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float k;
	if (is_pool) {
		k = pow(max(1.0 - length(q), 0.0), 1.7);
	} else {
		float r2 = dot(q, q);
		float core = exp(-r2 * mix(9.0, 2.6, v_far));
		float halo = pow(max(1.0 - sqrt(r2), 0.0), 2.0) * 0.45;
		// Moderate core so the warm colour survives (the Compatibility renderer clips at 1).
		k = core * 1.3 + halo;
	}
	// Capped: a few very hot pixels would turn into hard white blocks in the glow pass.
	ALBEDO = min(v_col * v_int * k, vec3(2.5));
}
