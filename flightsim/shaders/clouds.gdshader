// Fair-weather cumulus made of camera-facing "puff" billboards (one MultiMesh, one draw
// call). Each puff is shaded like a soft sphere lit by the sun: bright sunward tops, cool
// grey flat bases, a warm silver rim against the light; the edge is eroded with noise so
// the clusters read as cauliflower cumulus. Puffs wrap around the camera in a big tile and
// drift with the trade wind, so the sky is never empty wherever you fly.
// INSTANCE_CUSTOM: x = random, y = height inside the cloud (0 base .. 1 top),
// z = puff radius (m), w = cloud shade (0 dark core .. 1 sunlit fringe).
// Works on gl_compatibility and forward_plus (no depth texture reads).
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded, shadows_disabled;

uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
uniform vec3 sun_dir = vec3(0.3, 0.6, 0.2);         // towards the sun (world)
uniform vec3 sun_color : source_color = vec3(1.0, 0.95, 0.88);
uniform vec3 lit_color : source_color = vec3(1.0, 0.98, 0.95);
uniform vec3 shade_color : source_color = vec3(0.62, 0.68, 0.78);
uniform vec3 base_color : source_color = vec3(0.50, 0.55, 0.64);
uniform float brightness = 1.0;
uniform float opacity = 0.92;
uniform float tile = 24000.0;                       // wrap size (m)
uniform vec2 drift = vec2(-3.0, 0.4);               // m/s (trade wind towards the west)
// Clear sky over the volcano: x, z centre, inner / outer radius (m). A puff drifting over
// the cone was cut by its slopes and read as a blob / grey sheet hugging the flank.
uniform vec4 clear_zone = vec4(0.0, 0.0, 0.0, 0.0);

varying vec4 v_custom;
varying float v_fade;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	// Wrap around the camera and drift.
	vec2 rel = origin.xz + drift * TIME - CAMERA_POSITION_WORLD.xz;
	rel = mod(rel + tile * 0.5, tile) - tile * 0.5;
	vec3 wpos = vec3(CAMERA_POSITION_WORLD.x + rel.x, origin.y, CAMERA_POSITION_WORLD.z + rel.y);
	float r = INSTANCE_CUSTOM.z;
	float d = distance(wpos, CAMERA_POSITION_WORLD);
	// Fade puffs the camera flies into, and the far edge of the tile.
	v_fade = smoothstep(r * 0.35, r * 1.4, d) * (1.0 - smoothstep(tile * 0.36, tile * 0.5, length(rel)));
	v_fade *= smoothstep(clear_zone.z, clear_zone.w, distance(wpos.xz, clear_zone.xy));
	// Billboard: quad in the camera plane, centred on the wrapped puff position.
	vec3 right = INV_VIEW_MATRIX[0].xyz;
	vec3 up = INV_VIEW_MATRIX[1].xyz;
	vec3 world = wpos + (right * VERTEX.x + up * VERTEX.y) * r * 2.0;
	// Nudge towards the camera so neighbouring puffs intersect less harshly.
	world += normalize(CAMERA_POSITION_WORLD - wpos) * r * 0.3;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(world, 1.0));
	v_custom = INSTANCE_CUSTOM;
}

void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	float r2 = dot(q, q);
	if (r2 > 1.0) {
		discard;
	}
	// Eroded, lumpy edge.
	vec2 nuv = UV * 0.55 + v_custom.x * 7.3;
	float n = texture(noise_tex, nuv).r * 0.75 + texture(noise_tex, nuv * 1.9 + 0.3).b * 0.25;
	float edge = r2 + (n - 0.5) * 0.6;
	float a = 1.0 - smoothstep(0.42, 0.92, edge);
	// Flat bottoms: cut the lower part of base puffs.
	a *= mix(1.0 - smoothstep(0.1, 0.45, q.y), 1.0, smoothstep(0.0, 0.25, v_custom.y));

	// Sphere normal (view space -> world).
	vec3 nv = normalize(vec3(q.x, -q.y, sqrt(max(1.0 - r2, 0.0)) + 0.25));
	vec3 nw = normalize((INV_VIEW_MATRIX * vec4(nv, 0.0)).xyz);
	vec3 L = normalize(sun_dir);
	float diff = clamp(dot(nw, L) * 0.5 + 0.5, 0.0, 1.0);
	// Height in the cloud and the puff's own light level.
	float h = clamp(v_custom.y + (-q.y) * 0.18, 0.0, 1.0);
	float light = clamp(diff * 0.85 + h * 0.5 + v_custom.w * 0.2 - 0.42, 0.0, 1.0);
	vec3 col = mix(base_color, shade_color, smoothstep(0.0, 0.45, light));
	col = mix(col, lit_color, smoothstep(0.4, 0.95, light));
	col *= 1.0 + 0.3 * smoothstep(0.75, 1.0, light);   // sunlit tops slightly over-bright -> glow
	// Silver lining when looking towards the sun through thin edges.
	vec3 vdir = normalize((INV_VIEW_MATRIX * vec4(0.0, 0.0, -1.0, 0.0)).xyz);
	float vl = max(dot(vdir, L), 0.0);
	float back = pow(vl, 6.0);
	// Forward scattering: clouds towards the sun glow (bright rims, luminous thin parts)
	// instead of turning flat grey.
	// (uniform per puff: an edge-dependent rim would outline every single puff).
	col = mix(col, max(col, mix(shade_color, lit_color, 0.5)), pow(vl, 2.0) * 0.7);
	col += sun_color * back * 0.3;
	col *= 0.92 + 0.16 * n;
	ALBEDO = col * brightness;
	ALPHA = a * opacity * v_fade;
}
