class_name TelemetryGraph
extends Control
## Native vector _draw() rolling dual-trace engineering chart for the Godot HUD:
## - Cyan/amber trace: Simulated Room Odor Index (0..40 ppm, dashed 10 ppm comfort guide)
## - Emerald trace: Live Analytical Electrical Power Draw (0..PSU W, or flat 0 W on D05)
## - Translucent crimson vertical bands: Hardware-STO safety interlock / fault halt intervals

var odor_samples: Array[float] = []
var power_samples: Array[float] = []
var interlock_samples: Array[bool] = []
var psu_max_w: float = 288.0
var is_passive_0w: bool = false
var fan_running: bool = true
var redraw_count: int = 0

var _last_sig: String = ""


func _init() -> void:
	custom_minimum_size = Vector2(220, 96)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func set_series(
	odor: Array[float],
	power: Array[float],
	interlocks: Array[bool],
	rated_w: float,
	passive_0w: bool,
	fan_on: bool,
) -> void:
	odor_samples = odor.duplicate()
	power_samples = power.duplicate()
	interlock_samples = interlocks.duplicate()
	psu_max_w = maxf(rated_w, 0.0)
	is_passive_0w = passive_0w
	fan_running = fan_on
	# Hash full rolling window so scrolling bands or interior mutations at n==120 always trigger redraw
	var h_o: float = 0.0
	var h_p: float = 0.0
	var h_i: int = 0
	for idx in range(odor_samples.size()):
		h_o += odor_samples[idx] * float(idx + 1)
	for idx in range(power_samples.size()):
		h_p += power_samples[idx] * float(idx + 1)
	for idx in range(interlock_samples.size()):
		if interlock_samples[idx]:
			h_i += (idx + 1) * (idx + 3)
	var sig := "%d|%d|%d|%.3f|%.2f|%d|%.1f|%s|%s" % [
		odor_samples.size(),
		power_samples.size(),
		interlock_samples.size(),
		h_o,
		h_p,
		h_i,
		psu_max_w,
		str(passive_0w),
		str(fan_on),
	]
	if sig != _last_sig:
		_last_sig = sig
		redraw_count += 1
		queue_redraw()


func _draw() -> void:
	var w: float = size.x
	var h: float = size.y
	if w < 20.0 or h < 20.0:
		return

	# Chart frame & subtle grid
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.05, 0.07, 0.11, 0.94), true)
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.22, 0.32, 0.42, 0.85), false, 1.0)

	var pad_l := 6.0
	var pad_r := 6.0
	var pad_t := 16.0
	var pad_b := 16.0
	var plot_w := w - pad_l - pad_r
	var plot_h := h - pad_t - pad_b

	# Horizontal gridlines (25%, 50%, 75%)
	for k in [0.25, 0.50, 0.75]:
		var gy: float = pad_t + plot_h * k
		draw_line(Vector2(pad_l, gy), Vector2(w - pad_r, gy), Color(0.16, 0.22, 0.30, 0.65), 1.0)

	# 10 ppm odor comfort reference line (dashed amber)
	var y_10ppm: float = pad_t + plot_h * (1.0 - 10.0 / 40.0)
	var dx := pad_l
	while dx < w - pad_r:
		draw_line(
			Vector2(dx, y_10ppm),
			Vector2(minf(dx + 6.0, w - pad_r), y_10ppm),
			Color(0.95, 0.65, 0.18, 0.45),
			1.0
		)
		dx += 11.0

	var n: int = odor_samples.size()
	if n >= 2:
		var step_x: float = plot_w / float(maxi(n - 1, 1))

		# Crimson STO-halt highlight bands clamped strictly inside [pad_l, w - pad_r]
		var x_min := pad_l
		var x_max := w - pad_r
		for i in range(mini(n, interlock_samples.size())):
			if interlock_samples[i]:
				var bx: float = pad_l + float(i) * step_x
				var x0: float = maxf(x_min, bx - step_x * 0.5)
				var x1: float = minf(x_max, maxf(x0 + 2.5, bx + step_x * 0.5))
				draw_rect(
					Rect2(x0, pad_t, maxf(x1 - x0, 0.0), plot_h),
					Color(0.95, 0.22, 0.22, 0.22),
					true
				)

		# Power trace (emerald)
		if power_samples.size() == n:
			var denom_w: float = maxf(psu_max_w, 1.0)
			var p_pts := PackedVector2Array()
			for i in range(n):
				var frac_p: float = 0.0 if is_passive_0w else clampf(power_samples[i] / denom_w, 0.0, 1.0)
				p_pts.append(Vector2(pad_l + float(i) * step_x, pad_t + plot_h * (1.0 - frac_p)))
			draw_polyline(p_pts, Color(0.26, 0.88, 0.56, 0.92), 1.8, true)

		# Odor trace (cyan when captured, amber when fan off or rising > 8 ppm)
		var o_pts := PackedVector2Array()
		for i in range(n):
			var frac_o: float = clampf(odor_samples[i] / 40.0, 0.0, 1.0)
			o_pts.append(Vector2(pad_l + float(i) * step_x, pad_t + plot_h * (1.0 - frac_o)))
		var latest_o: float = odor_samples[n - 1]
		var o_col := Color(0.98, 0.62, 0.16, 0.96) if (not fan_running or latest_o > 8.0) else Color(0.24, 0.84, 0.98, 0.96)
		draw_polyline(o_pts, o_col, 2.0, true)

	# Compact legend text using default theme font
	var font := ThemeDB.fallback_font
	if font != null:
		var cur_o: float = odor_samples[n - 1] if n > 0 else 1.2
		var cur_p: float = power_samples[n - 1] if (n > 0 and power_samples.size() == n) else 0.0
		draw_string(
			font,
			Vector2(pad_l + 2.0, 12.0),
			"Odor: %.1f ppm (0-40)" % cur_o,
			HORIZONTAL_ALIGNMENT_LEFT,
			-1,
			10,
			Color(0.42, 0.88, 0.98)
		)
		var p_txt: String = "0 W (PASSIVE)" if is_passive_0w else "%.0f/%.0f W" % [cur_p, psu_max_w]
		draw_string(
			font,
			Vector2(pad_l, 12.0),
			p_txt,
			HORIZONTAL_ALIGNMENT_RIGHT,
			plot_w - 2.0,
			10,
			Color(0.32, 0.92, 0.58)
		)
		draw_string(
			font,
			Vector2(pad_l + 2.0, h - 4.0),
			"30s Telemetry (sim) · Red = STO Halt",
			HORIZONTAL_ALIGNMENT_LEFT,
			plot_w - 2.0,
			9,
			Color(0.62, 0.72, 0.82)
		)
