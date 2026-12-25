shader_type spatial;
render_mode cull_disabled, shadows_disabled;

// Inspect the stationary D02 mesh from +X, just in front of the gauge back.
// This only clips the rendered assembly. Tip stops use the full CAD triangles.
varying vec3 world;
uniform float cut_x;
uniform float top;
uniform float bottom;
uniform bool is_frame;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	// Keep the full crossbar but trim the baffle behind it so the viewer
	// can see the space between the longest tip and the baffle.
	float section_width = is_frame ? 0.022 : 0.050;
	if (world.x > cut_x || world.x < cut_x - section_width || world.y > top + 0.0001 || world.y < bottom - 0.085) {
		discard;
	}
	vec3 paint = vec3(0.11, 0.27, 0.46);
	if (is_frame) {
		paint = vec3(0.48, 0.26, 0.76);
	} else if (world.y < bottom - 0.0001) {
		paint = vec3(0.86, 0.37, 0.055);
	}
	// Mute distant surfaces, keeping the nearby crossbar or roller legible.
	float distance_from_cut = max(cut_x - world.x, bottom - world.y);
	paint = mix(paint, vec3(0.065, 0.102, 0.154), smoothstep(0.010, 0.047, distance_from_cut));
	ALBEDO = paint * (FRONT_FACING ? 1.0 : 0.70);
	EMISSION = paint * 0.22;
	ROUGHNESS = 0.8;
}
