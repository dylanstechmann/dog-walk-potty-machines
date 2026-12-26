shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;

// Draw the exported guards and posts only in the band used for the rod check.
uniform vec2 height_band;
uniform float center_x;
uniform vec2 post_x;
uniform bool is_frame;
varying vec3 world;

void vertex() {
	world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	if (world.y < height_band.x || world.y > height_band.y || abs(world.x - center_x) > 0.16) {
		discard;
	}
	if (is_frame && (world.x < post_x.x - 0.0001 || world.x > post_x.y + 0.0001)) {
		discard;
	}
	float edge = min(height_band.y - world.y, world.y - height_band.x);
	ALBEDO = is_frame ? vec3(0.57, 0.30, 0.99) : vec3(0.12, 0.55, 0.98);
	ALPHA = edge < 0.0015 ? 0.96 : (is_frame ? 0.44 : 0.22);
}
