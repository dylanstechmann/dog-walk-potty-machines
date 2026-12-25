extends Control
## Longitudinal projection of the same deployed slats and level pose used by TestRigViewer.

const INK := Color(0.82, 0.90, 0.97)
const CYAN := Color(0.37, 0.87, 0.95)
const AMBER := Color(1.0, 0.72, 0.32)
const RED := Color(1.0, 0.44, 0.38)

var fit: Dictionary = {}
var pose_name := "center"
var capacity := 0.0


func _init() -> void:
	custom_minimum_size = Vector2(220, 210)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func show_pose(data: Dictionary, pose: String, limit_kg: float) -> void:
	fit = data
	pose_name = pose
	capacity = limit_kg
	queue_redraw()


func _text(x: float, y: float, caption: String, color: Color = INK) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(x, y), caption, HORIZONTAL_ALIGNMENT_LEFT, -1, 11, color)


func _draw() -> void:
	if fit.is_empty():
		return
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.045, 0.067, 0.105))
	var width := size.x - 24.0
	var preview: Dictionary = fit["preview"]
	var pose: Dictionary = preview["poses"][pose_name]
	var slats: Array = preview["slats_x_min_max_z_mm"]
	var span := float(preview["slat_span_mm"])
	var left := float(slats[0][0])
	var baseline := float(slats[0][2])
	var x_scale := width / span
	var y_scale := 52.0 / maxf(float(slats[-1][2]) - baseline, 1.0)
	_text(12, 18, "SLAT PROFILE    /    %.1f mm span" % span, CYAN)
	_text(12, 35, "Side view   ·   Height exaggerated")
	for slat in slats:
		var x := 12.0 + (float(slat[0]) - left) * x_scale
		var y := 111.0 - (float(slat[2]) - baseline) * y_scale
		var w := (float(slat[1]) - float(slat[0])) * x_scale
		draw_rect(Rect2(x, y, w, 120.0 - y), Color(0.20, 0.34, 0.48))
		draw_line(Vector2(x, y), Vector2(x + w, y), INK, 1.5)
	var center := 12.0 + (float(pose["center_x_mm"]) - left) * x_scale
	var base := 111.0 - (float(pose["base_z_mm"]) - baseline) * y_scale
	var offset := float(preview["pad_offset_x_mm"]) * x_scale
	var radius := float(preview["pad_radius_mm"]) * x_scale
	draw_rect(Rect2(center - offset, base - 13, 2 * offset, 4), CYAN)
	for side in [-1, 1]:
		var x: float = center + side * offset
		draw_rect(Rect2(x - radius, base - 6, 2 * radius, 6), CYAN)
		draw_line(Vector2(x, base - 11), Vector2(x, base - 5), CYAN, 3)
		var gap := float(pose["rear_gap_mm" if side < 0 else "front_gap_mm"])
		if gap > 0:
			draw_line(Vector2(x, base), Vector2(x, base + gap * y_scale), AMBER, 2)
		_text(12 if side < 0 else size.x - 126, 136, "%s gap %.2f mm" % [
			"Rear" if side < 0 else "Front", gap
		], AMBER if gap > 0 else INK)

	var target := float(fit["proof_target_kg"])
	var scale_x := width / maxf(capacity, target)
	var margin := float(fit["proof_margin_kg"])
	_text(12, 162, "CTP-06    /    %.1f kg target" % target, CYAN)
	draw_rect(Rect2(12, 172, width, 7), Color(0.16, 0.23, 0.32))
	draw_rect(Rect2(12, 172, target * scale_x, 7), CYAN)
	if margin < 0:
		draw_rect(Rect2(12 + capacity * scale_x, 172, -margin * scale_x, 7), RED)
	_text(12, 198, "Limit %.1f kg    ·    %s" % [
		capacity, "%.1f kg short" % -margin if margin < 0 else "%.1f kg margin" % margin
	], RED if margin < 0 else INK)
