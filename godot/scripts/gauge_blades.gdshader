shader_type spatial;

// Gauge GLB local X runs along the handle. The tips point toward -Z.
varying vec2 local_mm;
uniform float shoulder;
uniform float selected_x;
uniform float half_span;
uniform vec3 touch_x;

void vertex() {
	local_mm = VERTEX.xz * 1000.0;
}

void fragment() {
	float x = local_mm.x;
	float reach = shoulder - local_mm.y;
	float selected_distance = abs(x - selected_x);
	vec3 contact = abs(vec3(x) - touch_x);
	bool touching = min(min(contact.x, contact.y), contact.z) < half_span + 0.01;
	vec3 paint = vec3(0.029, 0.066, 0.112);
	if (reach > 0.01) {
		paint = vec3(0.48, 0.6, 0.7);
		if (selected_distance < half_span + 0.01) {
			paint = vec3(0.015, 0.64, 0.57);
		}
		if (touching) {
			paint = vec3(0.99, 0.19, 0.085);
		}
	} else if (reach > -1.4 && selected_distance < half_span + 0.01) {
		paint = vec3(0.015, 0.64, 0.57);
	}
	ALBEDO = paint;
	ROUGHNESS = 0.72;
}
