extends Control
## Enlarged, centered plan crop. The X and Y scales match for both tip and slat edges.

const Map := preload("res://scripts/opening_map.gd")
const TIP := Color("53e3d3")
const OVER := Color("ff8068")

var selection: Dictionary


func _init() -> void:
	custom_minimum_size = Vector2(220, 210)


func show_selection(selected: Dictionary) -> void:
	selection = selected
	queue_redraw()


func _label(y: float, caption: String, color: Color = Map.INK) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(0, y), caption, HORIZONTAL_ALIGNMENT_CENTER, size.x, 12, color)


func _draw() -> void:
	if selection.is_empty():
		return
	var rect: Rect2 = selection["rect"]
	var blade: Array = selection["blade"]
	var kind := "SLAT GAP" if selection["kind"] == "gaps" else "DRAIN SLOT"
	draw_rect(Rect2(Vector2.ZERO, size), Map.BG)
	_label(18, "%s   ·   %.1f × %.1f mm" % [kind, rect.size.x, rect.size.y], Map.GOLD)
	var center := Vector2(size.x / 2, 89)
	var factor := minf(96.0 / blade[1], (size.x - 64) / maxf(rect.size.x, blade[0]))
	var opening := Rect2(Vector2.ZERO, rect.size * factor)
	opening.position = center - opening.size / 2
	var tip := Rect2(Vector2.ZERO, Vector2(blade[0], blade[1]) * factor)
	tip.position = center - tip.size / 2
	var crop := Rect2(12, 30, size.x - 24, 118)
	draw_rect(crop, Color("274359"))
	# A 5 mm grid gives both plan crops the same visual reference.
	var grid := Color("34566d")
	for i in range(-6, 7):
		var x := center.x + i * 5 * factor
		if x > crop.position.x and x < crop.end.x:
			draw_line(Vector2(x, crop.position.y), Vector2(x, crop.end.y), grid, 1)
	for i in range(-2, 3):
		var y := center.y + i * 5 * factor
		draw_line(Vector2(crop.position.x, y), Vector2(crop.end.x, y), grid, 1)
	draw_rect(opening.intersection(crop), Map.BG)
	draw_rect(tip, TIP)
	# The salmon strips show just the part of the blade extending onto material.
	for slab in [Rect2(crop.position, Vector2(opening.position.x - crop.position.x, crop.size.y)),
			Rect2(opening.end.x, crop.position.y, crop.end.x - opening.end.x, crop.size.y),
			Rect2(crop.position, Vector2(crop.size.x, opening.position.y - crop.position.y)),
			Rect2(crop.position.x, opening.end.y, crop.size.x, crop.end.y - opening.end.y)]:
		if slab.has_area() and slab.intersects(tip):
			draw_rect(slab.intersection(tip), OVER)
	for x in [opening.position.x, opening.end.x]:
		draw_line(Vector2(x, crop.position.y), Vector2(x, crop.end.y), Map.GOLD, 1)
	var font := ThemeDB.fallback_font
	draw_string(font, Vector2(22, 61), "Blade", HORIZONTAL_ALIGNMENT_LEFT, -1, 12, TIP)
	draw_line(Vector2(22, 68), Vector2(center.x, 68), TIP, 1.5)
	draw_string(font, Vector2(size.x - 66, 108), "Edge", HORIZONTAL_ALIGNMENT_RIGHT, 44, 12, Map.GOLD)
	draw_line(Vector2(opening.end.x, 115), Vector2(size.x - 22, 115), Map.GOLD, 1.5)
	draw_circle(Vector2(opening.end.x, 115), 2.5, Map.GOLD)
	_label(165, "Blade   %.1f × %.0f mm   ·   5 mm grid" % [blade[0], blade[1]], TIP)
	var relation: String = selection["relation"]
	var result: String = {"clear": "Space on both axes", "touch": "Edges align in plan", "overlap": "Material overlap"}[relation]
	_label(186, result, OVER if relation == "overlap" else Map.GOLD)
	_label(202, "Opening minus blade width    %+.2f mm" % (rect.size.x - blade[0]))
