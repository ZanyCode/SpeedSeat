// Airfield lights: one camera-facing glow sprite per MultiMesh instance (a unit QuadMesh).
// Instance COLOR = light colour. INSTANCE_CUSTOM:
//   x = kind: 0 steady, 1 PAPI box, 2 rotating beacon (green / white), 3 strobe (REIL),
//       4 apron floodlight head (only at dusk / night)
//   y = facing yaw (radians, 0 = +X) for directional lights
//   z = PAPI transition angle in degrees (kind 1), or flash phase 0..1 (kinds 2, 3)
//   w = 0 omni; 1 directional (only shows inside the facing half-space); 2 directional and
//       drawn through the low grass / scrub in front of it (PAPI, approach bars, REIL)
// `lights` (0 day .. 1 night) comes from the hour: small and faint by day, big glows at night.
// The PAPI colour logic mirrors AirportLights.papi_is_white() (unit-tested).
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled, skip_vertex_transform;

uniform float lights : hint_range(0.0, 1.0) = 0.0;
// 3D render height in pixels, set by airport.gd (VIEWPORT_SIZE is not reliable in the
// vertex stage on gl_compatibility).
uniform float viewport_h = 900.0;
uniform vec3 papi_red : source_color = vec3(1.0, 0.08, 0.04);
uniform vec3 papi_white : source_color = vec3(1.0, 0.95, 0.85);

varying vec3 v_col;
varying float v_int;
varying float v_far;
varying float v_core;

void vertex() {
	vec3 center = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	vec3 to_cam = CAMERA_POSITION_WORLD - center;
	float dist = max(length(to_cam), 0.1);
	int kind = int(INSTANCE_CUSTOM.x + 0.5);
	vec3 col = COLOR.rgb;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
	// Instance colours are sRGB values; Forward+ shades in linear space.
	col = pow(col, vec3(2.2));
#endif
	float inten = 1.0;

	// Directional lights fade out behind their facing direction.
	if (INSTANCE_CUSTOM.w > 0.5) {
		vec2 f = vec2(cos(INSTANCE_CUSTOM.y), sin(INSTANCE_CUSTOM.y));
		float c = dot(normalize(to_cam.xz + vec2(1e-4)), f);
		inten *= smoothstep(-0.05, 0.35, c);
	}
	if (kind == 1) {
		// PAPI: white above the box's transition angle, red below (~3' transition band).
		float ang = degrees(atan(to_cam.y, length(to_cam.xz)));
		col = mix(papi_red, papi_white, smoothstep(INSTANCE_CUSTOM.z - 0.04, INSTANCE_CUSTOM.z + 0.04, ang));
		inten *= 2.5 * mix(5.0, 1.0, lights);  // bright enough to read by day
	} else if (kind == 2) {
		// Rotating beacon: a green and a white flash per turn.
		float t = fract(TIME * 0.42 + INSTANCE_CUSTOM.z);
		float g = exp(-pow((t - 0.10) / 0.035, 2.0));
		float w = exp(-pow((t - 0.60) / 0.035, 2.0));
		col = vec3(0.15, 1.0, 0.35) * g + vec3(1.0, 0.97, 0.9) * w;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
		col = pow(col, vec3(2.2));
#endif
		inten *= 3.5 * smoothstep(0.2, 0.5, lights);
	} else if (kind == 3) {
		// Strobe: short double-bright flash once per second.
		float t = fract(TIME * 1.0 + INSTANCE_CUSTOM.z);
		inten *= 3.0 * (1.0 - smoothstep(0.0, 0.06, t)) * smoothstep(0.2, 0.5, lights);
	} else if (kind == 4) {
		inten *= 1.4 * smoothstep(0.2, 0.5, lights);
	}

	// Sprite size: a real-size glow up close, never smaller than a few pixels far away
	// (worked out in clip space, so the minimum is in real screen pixels).
	// PAPI boxes are the brightest lights on the field; the beacon reads from the volcano.
	float big = kind == 1 ? 1.8 : (kind == 2 ? 2.4 : (kind == 4 ? 1.6 : 1.0));
	float base = mix(kind == 1 ? 0.7 : 0.35, 2.2, lights) * big;
	float min_px = mix(2.5, 4.5, lights) * big;
	// By day far lights merge into the haze; at dusk / night they keep their brightness so
	// the lit runway rectangle reads from 5+ km (fog is off: additive fog would brighten).
	inten *= exp(-dist / mix(2500.0, 60000.0, lights)) * mix(0.35, 1.0, lights);

	vec3 vc = (VIEW_MATRIX * vec4(center, 1.0)).xyz;
	// Pull towards the camera so lights just above the ground are not cut by it (the paved
	// surface itself is pulled by 0.12 % of the distance, see paved.gdshader). Lights that
	// stand in the grass are pulled further (up to 30 m). Far away the coarse terrain LOD
	// can bulge over the flat runway: pull 1.5 % of the distance there (still far less
	// than any hill in front of the field).
	float pull = max(0.004 * dist + 0.4, 0.015 * dist);
	if (INSTANCE_CUSTOM.w > 1.5) {
		pull = max(pull, min(0.3 * dist, 30.0));
	}
	vc += normalize(-vc) * pull;
	vec4 clip = PROJECTION_MATRIX * vec4(vc, 1.0);
	float real_ndc = base * abs(PROJECTION_MATRIX[1][1]) / max(abs(clip.w), 0.01);
	float ndc = max(real_ndc, min_px * 2.0 / max(viewport_h, 1.0));
	vec2 aspect = vec2(abs(PROJECTION_MATRIX[0][0] / PROJECTION_MATRIX[1][1]), 1.0);
	POSITION = clip + vec4(VERTEX.xy * aspect * ndc * clip.w, 0.0, 0.0);
	VERTEX = vc;
	// Keep the energy per pixel sensible when the sprite is held at its minimum size.
	inten *= clamp(real_ndc / ndc * 4.0, 0.6, 1.0);
	NORMAL = vec3(0.0, 0.0, 1.0);
	v_col = col;
	v_int = inten;
	// Coloured taxi / threshold lights would saturate to white with a hot core.
	float sat = 1.0 - min(col.r, min(col.g, col.b)) / max(max(col.r, max(col.g, col.b)), 1e-3);
	v_core = kind == 1 ? 2.5 : mix(1.8, 0.8, smoothstep(0.3, 0.7, sat));
	// Held at its minimum pixel size: a fuller dot instead of a tiny core.
	v_far = kind == 1 ? max(1.0 - real_ndc / ndc, 0.75) : 1.0 - real_ndc / ndc;
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r2 = dot(q, q);
	float core = exp(-r2 * mix(14.0, 5.0, clamp(v_far, 0.0, 1.0)));
	float halo = pow(max(1.0 - sqrt(r2), 0.0), 2.0) * 0.45;
	// Capped: a few very hot pixels turn into hard white blocks in the glow pass.
	ALBEDO = min(v_col * v_int * (core * v_core + halo), vec3(2.5));
}
