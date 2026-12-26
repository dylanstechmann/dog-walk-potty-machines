extends Control
## Rigid vertical approach to the upper slat faces or through a D02 slot, with the three blades sharing one back.

const GuardCheck := preload("res://scripts/guard_check.gd")
const Map := preload("res://scripts/opening_map.gd")
const SELECTED := Color("53e3d3")
const CONTACT := Color("ff876d")

var opening: Dictionary


static func solve(
	preview: Dictionary, geometry: Dictionary, blades: Array, selected: Dictionary,
	mode: String, view: String, direction: int,
) -> Dictionary:
	var rect: Rect2 = selected["rect"]
	var center := rect.get_center()
	var index: int = selected["blade_index"]
	var lengths: Array = geometry["blade_lengths_mm"]
	var axes: Array = geometry["blade_centers_x_mm"]
	var anchor: float = axes[index] if mode == "tip" else (axes[0] + axes[-1]) / 2.0
	var back: float = center.x + blades[index][0] / 2.0
	var state := {
		"view": view, "mode": mode, "back": back, "anchor": anchor, "blades": blades, "geometry": geometry,
	}
	var touching := []
	if view == "guard":
		state["back"] = center.x + direction * blades[index][0] / 2.0
		state["guard"] = GuardCheck.solve(selected, state, direction)
		state["touching"] = touching
		state["stop"] = geometry["start_above_mm"]
		return state
	if view == "depth":
		var result := Map.depth_case(selected, selected["index"], mode)
		for hit in result["contacts"]:
			if not touching.has(hit["blade_mm"]):
				touching.append(hit["blade_mm"])
		state["depth_case"] = result
		state["stop"] = -float(result["depth_mm"])
		state["touching"] = touching
		return state
	var stop := 0.0
	for i in range(blades.size()):
		var y: float = center.y + axes[i] - anchor
		var half: float = blades[i][1] / 2.0
		for slat in preview["slats_x_min_max_z_mm"]:
			# Height of the selected tip when this blade reaches this slat.
			var h := roundi((slat[2] - selected["height"] + lengths[i] - lengths[index]) * 1000) * 0.001
			if h < stop:
				continue
			for tile in preview["slat_top_rectangles_mm"]:
				var dx := minf(back, slat[0] + tile[2]) - maxf(back - blades[i][0], slat[0] + tile[0])
				var dy := minf(y + half, tile[3]) - maxf(y - half, tile[1])
				# Include edges at half the exported mesh increment (opening midpoints).
				if roundi(dx * 2000) < 0 or roundi(dy * 2000) < 0:
					continue
				if h > stop:
					touching.clear()
					stop = h
				if not touching.has(blades[i][0]):
					touching.append(blades[i][0])
				break
	state["stop"] = stop
	state["touching"] = touching
	return state


func _init() -> void:
	custom_minimum_size = Vector2(220, 178)


func show_opening(data: Dictionary) -> void:
	opening = data
	queue_redraw()


func _text(x: float, y: float, label: String, tint: Color, width: float) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(x - width / 2, y), label, HORIZONTAL_ALIGNMENT_CENTER, width, 12, tint)


func _draw() -> void:
	if opening.is_empty() or not opening.has("approach"):
		return
	var state: Dictionary = opening["approach"]
	var geometry: Dictionary = state["geometry"]
	var axes: Array = geometry["blade_centers_x_mm"]
	var blades: Array = state["blades"]
	var lengths: Array = geometry["blade_lengths_mm"]
	var selected: int = opening["blade_index"]
	var rect: Rect2 = opening["rect"]
	var offset: float = axes[selected] - state["anchor"]
	var mid := size.x * 0.5
	var depth := state.has("depth_case")
	var plane := 104.0 if depth else 119.0
	var scale_mm := minf(0.88 if depth else 1.15, (size.x - 20) / 224.0)
	var shoulder: float = plane - (state["above"] + lengths[selected]) * scale_mm
	draw_rect(Rect2(Vector2.ZERO, size), Map.BG)
	_text(mid, 16, "SLOT DEPTH    /    End view" if depth else "BLADE ROW    /    End view", Map.INK, size.x)
	# Gold marks the reference plane. For a slot show the two ends of its opening.
	draw_line(Vector2(10, plane), Vector2(size.x - 10, plane), Map.GOLD, 1.5)
	if opening["kind"] == "slots":
		var w := rect.size.y * scale_mm
		draw_rect(Rect2(mid - w / 2, plane - 1, w, 3), Map.BG)
		var bottom := plane + 7
		if depth:
			bottom = plane + opening["depth_data"]["slat_thickness_mm"] * scale_mm
			draw_dashed_line(Vector2(10, bottom), Vector2(size.x - 10, bottom), Map.GOLD, 1, 4)
		for edge in [mid - w / 2, mid + w / 2]:
			draw_line(Vector2(edge, plane), Vector2(edge, bottom), Map.GOLD, 2)
	var left: float = mid + (axes[0] - state["anchor"]) * scale_mm
	var right: float = mid + (axes[-1] - state["anchor"]) * scale_mm
	draw_rect(Rect2(left - 14, shoulder - 6, right - left + 28, 6), Map.SLAT)
	var at_end: bool = state["progress"] == 100
	for i in range(blades.size()):
		var x: float = mid + (axes[i] - state["anchor"]) * scale_mm
		var w: float = blades[i][1] * scale_mm
		if depth:
			for hit in state["depth_case"]["contacts"]:
				if hit["blade_mm"] == blades[i][0]:
					var y: float = plane + hit["surface_depth_mm"] * scale_mm
					draw_line(Vector2(x - 14, y), Vector2(x + 14, y), Map.COLORS[hit["surface"]], 3)
		var touched: bool = at_end and state["touching"].has(blades[i][0])
		var tint := CONTACT if touched else (SELECTED if i == selected else Map.INK)
		var h: float = lengths[i] * scale_mm
		draw_rect(Rect2(x - w / 2, shoulder, w, h), tint)
		_text(x, shoulder - 10, "%.1f" % blades[i][0], tint, 38)
		if touched:
			draw_circle(Vector2(x, shoulder + h), 4, CONTACT)
	if depth:
		var status := "Lowering through slot" if state["above"] < 0 else "Approaching slat top"
		if at_end:
			status = "Underside limit reached"
			if not state["touching"].is_empty():
				var surface: String = Map.SURFACES[Map.surface(state["depth_case"])]
				status = "%.1f mm blade touches %s" % [state["touching"][0], surface.to_lower()] if state["touching"].size() == 1 else "Multiple blades touch together"
		_text(mid, 148, status, CONTACT if at_end and not state["touching"].is_empty() else Map.INK, size.x)
		_text(mid, 166, "Selected tip   ·   %.3f mm %s" % [absf(state["above"]), "above" if state["above"] > 0 else "deep"], SELECTED, size.x)
		return
	var status := "Approaching the slat tops"
	if at_end:
		status = "Plane reached without touch"
		if not state["touching"].is_empty():
			status = "%.1f mm blade touches first" % state["touching"][0] if state["touching"].size() == 1 else "Multiple blades touch together"
	_text(mid, 146, status, CONTACT if at_end and not state["touching"].is_empty() else Map.INK, size.x)
	_text(mid, 166, "Tip height %.2f mm   ·   Shift %+.0f mm" % [state["above"], offset], SELECTED, size.x)
