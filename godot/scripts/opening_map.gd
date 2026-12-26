extends Control
## Plan of the upper belt. Positions use the CAD coordinate system (+X forward, +Y left).

signal picked(index: int)

const INK := Color("d8e5f2")
const GOLD := Color("ffce63")
const SLAT := Color("426989")
const BG := Color("0a111c")

const SURFACES := {"belt": "Roller", "frame": "Frame", "limit": "Limit", "slat": "Slat"}
const COLORS := {"belt": Color("ffb451"), "frame": Color("c9a0ff"), "limit": Color("53e3d3"), "slat": Color("ff876d")}

var fit: Dictionary
var selection: Dictionary


static func openings(data: Dictionary) -> Dictionary:
	var slats: Array = data["preview"]["slats_x_min_max_z_mm"]
	var width: float = data["usable_deck_width_mm"]
	var gaps := []
	var slots := []
	for i in range(slats.size()):
		var slat: Array = slats[i]
		if i > 0:
			var prev: Array = slats[i - 1]
			gaps.append({
				"rect": Rect2(prev[1], -width / 2, slat[0] - prev[1], width),
				"height": maxf(slat[2], prev[2]), "step": absf(slat[2] - prev[2]),
			})
		for r in data["opening_screen"]["slot_rectangles_mm"]:
			slots.append({
				"rect": Rect2(slat[0] + r[0], r[1], r[2] - r[0], r[3] - r[1]),
				"height": slat[2], "step": 0.0,
			})
	return {"gaps": gaps, "slots": slots}


static func compare(rect: Rect2, blade: Array) -> String:
	var dx := roundi(rect.size.x * 1000) - roundi(blade[0] * 1000)
	var dy := roundi(rect.size.y * 1000) - roundi(blade[1] * 1000)
	var margin := mini(dx, dy)
	if margin < 0:
		return "overlap"
	return "touch" if margin == 0 else "clear"


static func depth_case(selected: Dictionary, index: int, mode: String) -> Dictionary:
	var data: Dictionary = selected["depth_data"]
	var profile: int = data["profile_by_slot"][index]
	return data["profiles"][profile][mode][selected["blade_index"]]


static func surface(result: Dictionary) -> String:
	return "limit" if result["contacts"].is_empty() else result["contacts"][0]["surface"]


func slot_surface(index: int) -> String:
	return surface(depth_case(selection, index, selection["approach"]["mode"]))


func jump_to_surface(key: String) -> void:
	var count: int = selection["group"].size()
	for step in range(1, count + 1):
		var index: int = (selection["index"] + step) % count
		if slot_surface(index) == key:
			picked.emit(index)
			return


func _init() -> void:
	custom_minimum_size = Vector2(220, 130)
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND


func show_selection(data: Dictionary, selected: Dictionary) -> void:
	fit = data
	selection = selected
	queue_redraw()


func _deck() -> Rect2:
	var span: float = fit["preview"]["slat_span_mm"]
	var width: float = fit["usable_deck_width_mm"]
	var scale_mm := minf((size.x - 16) / span, (size.y - 28) / width)
	var extent := Vector2(span, width) * scale_mm
	return Rect2((size - extent + Vector2(0, 16)) / 2, extent)


func _project(rect: Rect2) -> Rect2:
	var deck := _deck()
	var left: float = fit["preview"]["slats_x_min_max_z_mm"][0][0]
	var factor := deck.size.x / float(fit["preview"]["slat_span_mm"])
	return Rect2(deck.position.x + (rect.position.x - left) * factor,
		deck.get_center().y - rect.end.y * factor, rect.size.x * factor, rect.size.y * factor)


func _gui_input(event: InputEvent) -> void:
	if selection.is_empty() or not (event is InputEventMouseButton):
		return
	if event.button_index != MOUSE_BUTTON_LEFT or not event.pressed or not _deck().has_point(event.position):
		return
	var nearest := -1
	var distance := INF
	var group: Array = selection["group"]
	for i in range(group.size()):
		var d := _project(group[i]["rect"]).get_center().distance_squared_to(event.position)
		if d < distance:
			distance = d
			nearest = i
	accept_event()
	picked.emit(nearest)


func _draw() -> void:
	if selection.is_empty():
		return
	draw_rect(Rect2(Vector2.ZERO, size), BG)
	var group: Array = selection["group"]
	var caption := "Click a %s    ·    %d / %d    ·    [ / ]" % [
		"gap" if selection["kind"] == "gaps" else "slot", selection["index"] + 1, group.size()]
	draw_string(ThemeDB.fallback_font, Vector2(0, 14), caption, HORIZONTAL_ALIGNMENT_CENTER, size.x, 11, INK)
	var preview: Dictionary = fit["preview"]
	for slat in preview["slats_x_min_max_z_mm"]:
		for r in preview["slat_top_rectangles_mm"]:
			draw_rect(_project(Rect2(slat[0] + r[0], r[1], r[2] - r[0], r[3] - r[1])), SLAT)
	var depth: bool = selection.get("approach", {}).has("depth_case")
	var guard: Dictionary = selection.get("approach", {}).get("guard", {})
	for i in range(group.size()):
		var rect := _project(group[i]["rect"])
		if rect.size.x < 1:
			rect = rect.grow_individual((1 - rect.size.x) / 2, 0, (1 - rect.size.x) / 2, 0)
		var color: Color = COLORS[slot_surface(i)] if depth else Color("112433")
		if not guard.is_empty():
			color = COLORS["slat"] if guard["slots"].has(i) else Color("27516c")
		draw_rect(rect, color)
	var selected := _project(selection["rect"])
	draw_rect(selected.grow(1), GOLD, not depth and guard.is_empty())
	draw_circle(selected.get_center(), 6, GOLD, false, 1.5, true)
