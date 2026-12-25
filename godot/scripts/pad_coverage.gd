extends Control
## Project each faceted foot onto the actual slat pattern. Colors describe geometry only.

const PLANE := Color(0.25, 0.84, 0.79)
const LOWER := Color(0.99, 0.70, 0.29)
const OPEN := Color(0.43, 0.49, 0.59)
const INK := Color(0.85, 0.91, 0.98)
const PRESETS := {"rear": 10, "center": 50, "front": 90}

var pose: Dictionary = {}


static func _area(points: PackedVector2Array) -> float:
	var twice := 0.0
	for i in range(points.size()):
		twice += points[i].cross(points[(i + 1) % points.size()])
	return absf(twice) * 0.5


static func _project_pad(preview: Dictionary, outline: PackedVector2Array, x: float, y: float) -> Dictionary:
	var radius: float = preview["pad_radius_mm"]
	var patches := []
	var peak := -INF
	for slat in preview["slats_x_min_max_z_mm"]:
		if slat[0] >= x + radius or slat[1] <= x - radius:
			continue
		for rect in preview["slat_top_rectangles_mm"]:
			# Work in pad-local mm so the same clipped polygons drive area and drawing.
			var x0: float = slat[0] - x + rect[0]
			var x1: float = slat[0] - x + rect[2]
			var y0: float = rect[1] - y
			var y1: float = rect[3] - y
			if x0 >= radius or x1 <= -radius or y0 >= radius or y1 <= -radius:
				continue
			var tile := PackedVector2Array([
				Vector2(x0, y0), Vector2(x1, y0), Vector2(x1, y1), Vector2(x0, y1)
			])
			for polygon in Geometry2D.intersect_polygons(outline, tile):
				var area := _area(polygon)
				if area > 0.000001:
					patches.append({"points": polygon, "height": slat[2], "area": area})
					peak = maxf(peak, slat[2])
	return {"peak": peak, "patches": patches}


static func project(preview: Dictionary, step: int) -> Dictionary:
	var travel: Array = preview["travel_x_mm"]
	var x := lerpf(travel[0], travel[1], step * 0.01)
	var radius: float = preview["pad_radius_mm"]
	var sides := int(preview["pad_sides"])
	var outline := PackedVector2Array()
	for i in range(sides):
		var angle := i * TAU / sides
		outline.append(Vector2(cos(angle), sin(angle)) * radius)
	var pads := []
	var base := -INF
	for dx in [-float(preview["pad_offset_x_mm"]), float(preview["pad_offset_x_mm"])]:
		for dy in [float(preview["pad_offset_y_mm"]), -float(preview["pad_offset_y_mm"])]:
			var pad := _project_pad(preview, outline, x + dx, dy)
			if pad["patches"].is_empty():
				push_error("Cradle projection outside the validated slat surface")
				return {}
			pads.append(pad)
			base = maxf(base, pad["peak"])

	var plane := 0.0
	var below := 0.0
	var area: float = preview["pad_area_mm2"]
	for pad in pads:
		var at_plane := 0.0
		var lower := 0.0
		for patch in pad["patches"]:
			if patch["height"] == base:
				at_plane += patch["area"]
			else:
				lower += patch["area"]
		pad["at_plane_mm2"] = at_plane
		pad["below_mm2"] = lower
		pad["opening_mm2"] = maxf(0, area - at_plane - lower)
		pad["gap_mm"] = base - pad["peak"]
		plane += at_plane
		below += lower
	return {
		"step": step, "center_x_mm": x, "base_z_mm": base,
		"rear_gap_mm": minf(pads[0]["gap_mm"], pads[1]["gap_mm"]),
		"front_gap_mm": minf(pads[2]["gap_mm"], pads[3]["gap_mm"]),
		"outline": outline, "radius": radius, "pads": pads, "area": area,
		"at_plane_pct": 25.0 * plane / area, "below_pct": 25.0 * below / area,
		"opening_pct": maxf(0, 100.0 - 25.0 * (plane + below) / area),
	}


func _init() -> void:
	custom_minimum_size = Vector2(220, 126)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func show_pose(data: Dictionary) -> void:
	pose = data
	queue_redraw()


func _caption(x: float, y: float, label: String, color: Color) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(x - 32, y), label, HORIZONTAL_ALIGNMENT_CENTER, 64, 11, color)


func _map(points: PackedVector2Array, center: Vector2, scale_mm: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in points:
		out.append(center + Vector2(p.x, -p.y) * scale_mm)
	return out


func _draw() -> void:
	if pose.is_empty():
		return
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.045, 0.067, 0.105))
	var w := size.x / 4.0
	var scale_mm := minf(w * 0.38, 23.0) / float(pose["radius"])
	_caption(w, 14, "REAR", INK)
	_caption(3 * w, 14, "FRONT", INK)
	draw_line(Vector2(2 * w, 8), Vector2(2 * w, 85), Color(0.21, 0.32, 0.43))
	for i in range(4):
		var pad: Dictionary = pose["pads"][i]
		var center := Vector2((i + 0.5) * w, 43)
		var border := _map(pose["outline"], center, scale_mm)
		draw_colored_polygon(border, OPEN)
		for patch in pad["patches"]:
			var color := PLANE if patch["height"] == pose["base_z_mm"] else LOWER
			draw_colored_polygon(_map(patch["points"], center, scale_mm), color)
		border.append(border[0])
		draw_polyline(border, INK, 1.0, true)
		var pct: float = 100.0 * pad["at_plane_mm2"] / pose["area"]
		_caption(center.x, 82, "%s  %.2f%%" % ["L" if i % 2 == 0 else "R", pct], PLANE)
	draw_line(Vector2(8, 89), Vector2(size.x - 8, 89), Color(0.21, 0.32, 0.43))
	for i in range(3):
		var x := (i + 0.5) * size.x / 3.0
		var color: Color = [PLANE, LOWER, Color(0.74, 0.78, 0.85)][i]
		_caption(x, 103, ["At plane", "Below", "Opening"][i], color)
		_caption(x, 119, "%.2f%%" % pose[["at_plane_pct", "below_pct", "opening_pct"][i]], color)
