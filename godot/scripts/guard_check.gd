extends Control
## Plan at rod height. The side panels and posts have a constant section over the rod travel.

const BG := Color("0a111c")
const INK := Color("d8e5f2")
const ROD := Color("ffce63")
const HIT := Color("ff876d")
const POST := Color("c9a0ff")
const PANEL := Color("6cb8ed")

var selection: Dictionary


static func solve(opening: Dictionary, state: Dictionary, direction: int) -> Dictionary:
	var data: Dictionary = opening["guard_data"]
	var rod: Dictionary = data["rod"]
	var center: Vector2 = opening["rect"].get_center()
	var width: float = rod["width_mm"]
	var length: float = rod["end_mm"] - rod["start_mm"]
	var start_y: float = center.y + direction * (rod["start_mm"] - state["anchor"])
	var footprint := Rect2(state["back"], start_y, -direction * width, direction * length).abs()
	var hits := []
	var walls := {}
	for part in data["side_rectangles_mm"]:
		for r in data["side_rectangles_mm"][part]:
			var wall := Rect2(r[0], r[1], r[2] - r[0], r[3] - r[1])
			if direction * wall.get_center().y > 0:
				walls[part] = wall
			if footprint.intersects(wall, true):
				hits.append(part)
	var slots := {}
	for case in data["cases"]:
		if case["mode"] == state["mode"] and case["direction_y"] == direction and case["blade_mm"] == opening["blade"][0]:
			for part in case["slots_by_part"]:
				for number in case["slots_by_part"][part]:
					slots[int(number) - 1] = true
			break
	return {"direction": direction, "footprint": footprint, "walls": walls, "hits": hits, "slots": slots}


static func next_overlap(opening: Dictionary) -> Dictionary:
	var state: Dictionary = opening["approach"]
	var direction: int = state["guard"]["direction"]
	var best := {}
	var count: int = opening["group"].size()
	var distance := count + 1
	for case in opening["guard_data"]["cases"]:
		if case["direction_y"] != direction:
			continue
		for hits in case["slots_by_part"].values():
			for number in hits:
				var delta: int = int(number) - 1 - opening["index"]
				if delta <= 0:
					delta += count
				if delta < distance:
					distance = delta
					best = {"index": int(number) - 1, "mode": case["mode"], "blade": case["blade_mm"]}
	return best


func _init() -> void:
	custom_minimum_size = Vector2(220, 176)


func show_opening(opening: Dictionary) -> void:
	selection = opening
	queue_redraw()


func _label(y: float, text: String, tint: Color) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(0, y), text, HORIZONTAL_ALIGNMENT_CENTER, size.x, 12, tint)


func _draw() -> void:
	if not selection.get("approach", {}).has("guard"):
		return
	var check: Dictionary = selection["approach"]["guard"]
	var rod: Rect2 = check["footprint"]
	var panel: Rect2 = check["walls"]["safety_guard"]
	var direction: int = check["direction"]
	var side := "+Y" if direction > 0 else "−Y"
	draw_rect(Rect2(Vector2.ZERO, size), BG)
	_label(18, "ROD PLAN    /    Toward " + side, INK)
	# Horizontal is Y, vertical is X. Scale the detail to include the rod and side panel.
	var left := minf(rod.position.y, panel.position.y)
	var right := maxf(rod.end.y, panel.end.y)
	var factor := minf((size.x - 32) / (right - left), 2.5)
	var clip := Rect2(9, 30, size.x - 18, 90)
	var center := Vector2(rod.get_center().x, (left + right) / 2)
	var boxes := {}
	for key in ["frame", "safety_guard", "rod"]:
		var rect: Rect2 = rod if key == "rod" else check["walls"][key]
		var extent := Vector2(rect.size.y, rect.size.x) * factor
		var delta := rect.get_center() - center
		var pos := clip.get_center() + Vector2(delta.y, -delta.x) * factor
		var box := Rect2(pos - extent / 2, extent).intersection(clip)
		boxes[key] = box
		if box.has_area():
			var color := ROD if key == "rod" else (PANEL if key == "safety_guard" else POST)
			draw_rect(box, color if key == "rod" else Color(color, 0.54))
			draw_rect(box, color, false, 1)
	for key in check["hits"]:
		draw_rect(boxes["rod"].intersection(boxes[key]), HIT)
	var dx := maxf(rod.position.x - panel.end.x, panel.position.x - rod.end.x)
	var dy := maxf(rod.position.y - panel.end.y, panel.position.y - rod.end.y)
	var caption := "Rod overlaps side guard"
	if dx > 0:
		caption = "Past guard end   ·   %.1f mm in X" % dx
	elif dy > 0:
		caption = "To side guard   ·   %.1f mm in Y" % dy
		var a: Rect2 = boxes["rod"] if direction > 0 else boxes["safety_guard"]
		var b: Rect2 = boxes["safety_guard"] if direction > 0 else boxes["rod"]
		var y := clip.get_center().y
		draw_dashed_line(Vector2(a.end.x, y), Vector2(b.position.x, y), INK, 1, 4)
		for x in [a.end.x, b.position.x]:
			draw_line(Vector2(x, y - 6), Vector2(x, y + 6), INK, 1.5)
	elif check["hits"].has("frame"):
		caption = "Rod overlaps guard and post"
	_label(141, caption, HIT if not check["hits"].is_empty() else INK)
	_label(162, "%d of %d slots overlap in this setup" % [check["slots"].size(), selection["group"].size()], INK)
