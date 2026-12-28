class_name HILConsolePanel
extends Control
## Native vector _draw() multi-channel oscilloscope plotting deterministic 1 ms safety HIL
## scenarios (HIL-01..HIL-22) from catalog.json with threshold limit lines, fault-onset marker,
## live scrubbed playhead, and interpolated hardware-state readout.

var scenario: Dictionary = {}
var progress: float = 0.65
var redraw_count: int = 0

var _last_sid: String = ""
var _last_len: int = -1
var _last_progress: float = -1.0
var _step_keys: Array = []


func _init() -> void:
	custom_minimum_size = Vector2(220, 214)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func set_scenario(sc: Dictionary, prog: float) -> void:
	scenario = sc
	_step_keys = sc.get("step_keys", [])
	if is_nan(prog) or is_inf(prog):
		prog = 0.0
	progress = clampf(prog, 0.0, 1.0)
	var sid: String = str(sc.get("scenario_id", ""))
	var samples: Array = sc.get("trace_samples", [])
	if sid != _last_sid or samples.size() != _last_len or progress != _last_progress:
		_last_sid = sid
		_last_len = samples.size()
		_last_progress = progress
		redraw_count += 1
		queue_redraw()


func get_interpolated_sample() -> Dictionary:
	var samples: Array = scenario.get("trace_samples", [])
	if samples.is_empty():
		return {}
	if samples.size() == 1:
		return (samples[0] as Dictionary).duplicate()
	var xk: String = str(scenario.get("trace_x_key", "t_ms"))
	var x_min: float = float((samples[0] as Dictionary).get(xk, 0.0))
	var x_max: float = float((samples[samples.size() - 1] as Dictionary).get(xk, 1.0))
	if x_max <= x_min:
		return (samples[samples.size() - 1] as Dictionary).duplicate()
	var target_x: float = lerpf(x_min, x_max, progress)
	for i in range(samples.size() - 1):
		var s0: Dictionary = samples[i]
		var s1: Dictionary = samples[i + 1]
		var a: float = float(s0.get(xk, 0.0))
		var b: float = float(s1.get(xk, 0.0))
		if target_x <= b or i == samples.size() - 2:
			var span: float = b - a
			var t: float = 0.0 if absf(span) < 1e-9 else clampf((target_x - a) / span, 0.0, 1.0)
			var out: Dictionary = {}
			for k in s0.keys():
				var v0: float = float(s0.get(k, 0.0))
				var v1: float = float(s1.get(k, v0))
				# Preserve discrete electrical edges during both forward and reverse scrubs.
				if k in _step_keys:
					out[k] = v0 if target_x < b - 1e-9 else v1
				else:
					out[k] = lerpf(v0, v1, t)
			out[xk] = target_x
			return out
	return (samples[samples.size() - 1] as Dictionary).duplicate()


func _draw() -> void:
	var w: float = size.x
	var h: float = size.y
	if w < 24.0 or h < 40.0:
		return

	draw_rect(Rect2(Vector2.ZERO, size), Color(0.04, 0.06, 0.10, 0.96), true)
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.24, 0.36, 0.48, 0.90), false, 1.2)

	var font := ThemeDB.fallback_font
	var sid: String = str(scenario.get("scenario_id", "HIL"))
	var mid: String = str(scenario.get("machine_id", "")).to_upper()
	var xk: String = str(scenario.get("trace_x_key", "t_ms"))
	var xu: String = str(scenario.get("trace_x_unit", "ms"))
	var samples: Array = scenario.get("trace_samples", [])
	var channels: Array = scenario.get("trace_channels", [])
	var passed: bool = bool(scenario.get("passed", true))

	var pad_l := 8.0
	var pad_r := 8.0
	var pad_t := 30.0
	var pad_b := 40.0
	var plot_w := maxf(w - pad_l - pad_r, 10.0)
	var plot_h := maxf(h - pad_t - pad_b, 10.0)

	# Oscilloscope inner frame & gridlines
	draw_rect(Rect2(pad_l, pad_t, plot_w, plot_h), Color(0.06, 0.09, 0.14, 1.0), true)
	draw_rect(Rect2(pad_l, pad_t, plot_w, plot_h), Color(0.18, 0.27, 0.38, 0.85), false, 1.0)
	for frac in [0.25, 0.50, 0.75]:
		var gy: float = pad_t + plot_h * frac
		draw_line(Vector2(pad_l, gy), Vector2(pad_l + plot_w, gy), Color(0.14, 0.20, 0.28, 0.75), 1.0)
		var gx: float = pad_l + plot_w * frac
		draw_line(Vector2(gx, pad_t), Vector2(gx, pad_t + plot_h), Color(0.12, 0.18, 0.26, 0.55), 1.0)

	var x_min: float = 0.0
	var x_max: float = 1.0
	if samples.size() >= 2:
		x_min = float((samples[0] as Dictionary).get(xk, 0.0))
		x_max = float((samples[samples.size() - 1] as Dictionary).get(xk, 1.0))
		if x_max <= x_min:
			x_max = x_min + 1.0
	elif samples.size() == 1:
		x_min = float((samples[0] as Dictionary).get(xk, 0.0))
		x_max = x_min + 1.0

	var x_span: float = maxf(x_max - x_min, 1e-6)
	var onset_x: float = float(scenario.get("fault_onset_x", 0.0))
	if onset_x > x_min and onset_x < x_max:
		var ox_px: float = pad_l + clampf((onset_x - x_min) / x_span, 0.0, 1.0) * plot_w
		draw_line(Vector2(ox_px, pad_t), Vector2(ox_px, pad_t + plot_h), Color(0.96, 0.26, 0.28, 0.65), 1.4)

	# Semantic event jump tick marks along the top plot rail (all 22 scenarios)
	var events: Dictionary = scenario.get("events", {})
	for ev_label in events.keys():
		var ev_x: float = float(events[ev_label])
		if ev_x > x_min and ev_x < x_max:
			var ex_px: float = pad_l + clampf((ev_x - x_min) / x_span, 0.0, 1.0) * plot_w
			draw_line(Vector2(ex_px, pad_t), Vector2(ex_px, pad_t + 6.0), Color(0.98, 0.80, 0.30, 0.85), 1.5)
			draw_line(Vector2(ex_px, pad_t + plot_h - 4.0), Vector2(ex_px, pad_t + plot_h), Color(0.98, 0.80, 0.30, 0.55), 1.2)

	var interp := get_interpolated_sample()
	var playhead_x: float = pad_l + progress * plot_w

	# Draw channel threshold limit lines & vector polylines
	var placed_lim_ys: Array[float] = []
	for ch_idx in range(channels.size()):
		var ch: Dictionary = channels[ch_idx]
		var ck: String = str(ch.get("key", ""))
		var vmin: float = float(ch.get("min_val", 0.0))
		var vmax: float = float(ch.get("max_val", 1.0))
		var vspan: float = maxf(vmax - vmin, 1e-6)
		var col := Color.html(str(ch.get("color_hex", "#38bdf8")))

		var lim_lbl: String = str(ch.get("limit_label", ""))
		if not lim_lbl.is_empty():
			var lval: float = float(ch.get("limit_val", 0.0))
			var ly: float = pad_t + plot_h * (1.0 - clampf((lval - vmin) / vspan, 0.0, 1.0))
			var dx := pad_l
			while dx < pad_l + plot_w:
				draw_line(
					Vector2(dx, ly),
					Vector2(minf(dx + 6.0, pad_l + plot_w), ly),
					Color(0.98, 0.74, 0.20, 0.72),
					1.2
				)
				dx += 10.0
			if font != null:
				# Wave 9A Minor #4: high-contrast dark pill background + vertical collision guard
				var txt_y: float = maxf(pad_t + 11.0, ly - 3.0)
				for prev_y in placed_lim_ys:
					if absf(txt_y - prev_y) < 13.0:
						txt_y = minf(pad_t + plot_h - 3.0, ly + 11.0)
				placed_lim_ys.append(txt_y)
				var str_sz: Vector2 = font.get_string_size(lim_lbl, HORIZONTAL_ALIGNMENT_LEFT, -1, 9)
				var pill_w: float = minf(str_sz.x + 8.0, plot_w - 6.0)
				var pill_x: float = pad_l + plot_w - pill_w - 3.0
				draw_rect(
					Rect2(pill_x, txt_y - 9.0, pill_w, 12.0),
					Color(0.04, 0.06, 0.10, 0.90),
					true
				)
				draw_string(
					font,
					Vector2(pill_x + 4.0, txt_y),
					lim_lbl,
					HORIZONTAL_ALIGNMENT_LEFT,
					pill_w - 6.0,
					9,
					Color(0.98, 0.80, 0.30)
				)

		if samples.size() >= 2:
			var pts := PackedVector2Array()
			for s in samples:
				var sd: Dictionary = s
				var sx: float = pad_l + clampf((float(sd.get(xk, x_min)) - x_min) / x_span, 0.0, 1.0) * plot_w
				var sy: float = pad_t + plot_h * (1.0 - clampf((float(sd.get(ck, vmin)) - vmin) / vspan, 0.0, 1.0))
				if ck in _step_keys and not pts.is_empty() and pts[-1].y != sy:
					pts.append(Vector2(sx, pts[-1].y))
				pts.append(Vector2(sx, sy))
			draw_polyline(pts, col, 2.2, true)
		elif samples.size() == 1:
			# Wave 9A Minor #4: align 1-sample dot X coordinate with playhead_x
			var sd0: Dictionary = samples[0]
			var sy0: float = pad_t + plot_h * (1.0 - clampf((float(sd0.get(ck, vmin)) - vmin) / vspan, 0.0, 1.0))
			draw_circle(Vector2(playhead_x, sy0), 3.5, col)

		if interp.has(ck):
			var cur_y: float = pad_t + plot_h * (1.0 - clampf((float(interp[ck]) - vmin) / vspan, 0.0, 1.0))
			draw_circle(Vector2(playhead_x, cur_y), 4.0, col)
			draw_circle(Vector2(playhead_x, cur_y), 2.0, Color(0.98, 0.99, 1.0))

	# Vertical playhead cursor
	draw_line(
		Vector2(playhead_x, pad_t),
		Vector2(playhead_x, pad_t + plot_h),
		Color(0.96, 0.98, 1.0, 0.80),
		1.4
	)

	if font != null:
		var cur_t: float = float(interp.get(xk, lerpf(x_min, x_max, progress)))
		var hdr_left: String = "%s · %s · %s" % [sid, mid, "SIM PASS" if passed else "FAIL"]
		var hdr_col := Color(0.34, 0.94, 0.58) if passed else Color(0.98, 0.30, 0.30)
		draw_string(font, Vector2(pad_l + 2.0, 13.0), hdr_left, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, hdr_col)
		draw_string(
			font,
			Vector2(pad_l, 13.0),
			"t=%.2f / %.2f %s" % [cur_t, x_max, xu],
			HORIZONTAL_ALIGNMENT_RIGHT,
			plot_w - 2.0,
			10,
			Color(0.84, 0.90, 0.98)
		)
		draw_string(
			font,
			Vector2(pad_l + 2.0, 25.0),
			"%s · %s (1 ms sim, unmeasured)" % [str(scenario.get("fmea_ref", "")), str(scenario.get("ctp_ref", ""))],
			HORIZONTAL_ALIGNMENT_LEFT,
			plot_w - 4.0,
			9,
			Color(0.68, 0.78, 0.88)
		)
		# Channel live readout footer lines (up to 2 channels)
		for ch_idx in range(mini(channels.size(), 2)):
			var ch: Dictionary = channels[ch_idx]
			var ck: String = str(ch.get("key", ""))
			var col := Color.html(str(ch.get("color_hex", "#38bdf8")))
			var cur_val: float = float(interp.get(ck, 0.0))
			var txt := "%s: %.2f %s" % [str(ch.get("label", ck)), cur_val, str(ch.get("unit", ""))]
			var fy: float = pad_t + plot_h + 15.0 + float(ch_idx) * 14.0
			draw_string(font, Vector2(pad_l + 2.0, fy), txt, HORIZONTAL_ALIGNMENT_LEFT, plot_w - 4.0, 10, col)
