class_name ZoneFitDiagram
extends Control
## Native _draw() 2D cross-section & plan diagram for Wave 18 read-only CTP zone
## and fixture-fit inspection across D01-D05 (roller aprons, rear relief grates,
## sto_drop_timer_mount, pedal_abuse_load_adapter, smoke_tracer_plenum_shroud).

const BG := Color("0a111c")
const FRAME := Color("274359")
const SLAT := Color("426989")
const INK := Color("d8e5f2")
const MUTED := Color("8ca3ba")
const TEAL := Color("53e3d3")
const GOLD := Color("ffce63")
const HIT := Color("ff876d")
const BLUE := Color("6cb8ed")
const VIOLET := Color("c9a0ff")
const AMBER := Color("ffb451")

var mode: String = ""
var machine_id: String = ""
var fit_data: Dictionary = {}


func _init() -> void:
	custom_minimum_size = Vector2(220, 212)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL


func show_zone(new_mode: String, mid: String, fit: Dictionary) -> void:
	mode = new_mode
	machine_id = mid
	fit_data = fit
	queue_redraw()


func _label(y: float, text: String, tint: Color = INK, fsize: int = 11) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(4, y), text, HORIZONTAL_ALIGNMENT_CENTER, size.x - 8, fsize, tint)


func _draw() -> void:
	if mode.is_empty() or fit_data.is_empty():
		return
	draw_rect(Rect2(Vector2.ZERO, size), BG, true)
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.20, 0.31, 0.42, 0.85), false, 1.0)
	if mode == "apron_rear" or mode == "apron_front":
		_draw_roller_apron(mode.trim_prefix("apron_"))
	elif mode == "grate":
		_draw_relief_grate()
	elif mode == "timer_clamp":
		_draw_timer_clamp()
	elif mode == "pedal_adapter":
		_draw_pedal_adapter()
	elif mode == "plenum_shroud":
		_draw_plenum_shroud()


func _draw_roller_apron(end: String) -> void:
	var ap: Dictionary = fit_data.get("roller_aprons", {})
	var e: Dictionary = ap.get(end, {})
	if e.is_empty():
		return
	var title := "%s  ·  %s ROLLER APRON" % [machine_id.to_upper(), end.to_upper()]
	var ov := float(e.get("solid_overlap_mm", 0.0))
	var obs: Dictionary = e.get("nearest_obstacle", {})
	var obs_x = obs.get("x_mm", null)
	var obs_z = obs.get("z_mm", null)
	_label(17, title, HIT if ov > 0.0 else GOLD, 11)

	var plot := Rect2(12, 26, size.x - 24, 128)
	draw_rect(plot, Color("101b29"), true)

	var rx: Array = e["roller_x_mm"]
	var rz: Array = e["roller_z_mm"]
	var slat_x := float(e["slat_edge_x_mm"])
	var slat_z := float(e["slat_top_z_mm"])
	var probe_d := float(ap.get("probe_diameter_mm", 12.0))
	var r_cx := (float(rx[0]) + float(rx[1])) * 0.5
	var r_cz := (float(rz[0]) + float(rz[1])) * 0.5
	var r_rad := float(e["roller_diameter_mm"]) * 0.5

	# Compute local X bounds covering slat stub, roller, and obstacle (if any)
	var x_lo := minf(float(rx[0]), slat_x - 36.0)
	var x_hi := maxf(float(rx[1]), slat_x + 36.0)
	if obs_x != null:
		x_lo = minf(x_lo, float(obs_x[0]))
		x_hi = maxf(x_hi, float(obs_x[1]))
	else:
		x_hi = maxf(x_hi, float(rx[1]) + 42.0)
	var pad_x := 16.0
	x_lo -= pad_x
	x_hi += pad_x
	var z_lo := float(rz[0]) - 18.0
	var z_hi := maxf(slat_z, float(rz[1])) + 28.0
	if obs_z != null:
		z_hi = maxf(z_hi, minf(float(obs_z[1]), slat_z + 40.0))

	var sc := minf(plot.size.x / maxf(x_hi - x_lo, 1.0), plot.size.y / maxf(z_hi - z_lo, 1.0))
	var x_mid := (x_lo + x_hi) * 0.5
	var z_mid := (z_lo + z_hi) * 0.5
	var to_px := func(x_mm: float, z_mm: float) -> Vector2:
		return Vector2(
			plot.get_center().x + (x_mm - x_mid) * sc,
			plot.get_center().y - (z_mm - z_mid) * sc
		)

	# Outermost slat block (14 mm thick)
	var s_a := slat_x if end == "rear" else slat_x - 35.0
	var s_b := slat_x + 35.0 if end == "rear" else slat_x
	var sp0: Vector2 = to_px.call(s_a, slat_z)
	var sp1: Vector2 = to_px.call(s_b, slat_z - 14.0)
	var srect := Rect2(sp0, sp1 - sp0).intersection(plot)
	if srect.has_area():
		draw_rect(srect, SLAT, true)
		draw_rect(srect, INK, false, 1.0)

	# Roller circle
	var rc: Vector2 = to_px.call(r_cx, r_cz)
	draw_circle(rc, r_rad * sc, Color(BLUE, 0.35))
	draw_arc(rc, r_rad * sc, 0.0, TAU, 36, BLUE, 1.6, true)

	# Nearest obstacle (clipped to plot)
	if obs_x != null and obs_z != null:
		var ox0 := float(obs_x[0])
		var ox1 := float(obs_x[1])
		if absf(ox1 - ox0) < 2.0:
			ox0 -= 10.0
		var op0: Vector2 = to_px.call(ox0, float(obs_z[1]))
		var op1: Vector2 = to_px.call(ox1, float(obs_z[0]))
		var orect := Rect2(op0, op1 - op0).intersection(plot)
		if orect.has_area():
			draw_rect(orect, Color(VIOLET, 0.42), true)
			draw_rect(orect, VIOLET, false, 1.2)
		# Highlight solid overlap in bright coral/red
		if ov > 0.0:
			var ov_x0 := maxf(float(rx[0]), float(obs_x[0]))
			var ov_x1 := minf(float(rx[1]), float(obs_x[1]))
			var ov_z0 := maxf(float(rz[0]), float(obs_z[0]))
			var ov_z1 := minf(float(rz[1]), float(obs_z[1]))
			var hp0: Vector2 = to_px.call(ov_x0, ov_z1)
			var hp1: Vector2 = to_px.call(ov_x1, ov_z0)
			var hrect := Rect2(hp0, hp1 - hp0).intersection(plot)
			if hrect.has_area():
				draw_rect(hrect, Color(HIT, 0.80), true)
				draw_rect(hrect, HIT, false, 1.6)
	else:
		var open_x: float = (to_px.call(float(rx[1]) + 18.0, slat_z)).x
		draw_dashed_line(Vector2(open_x, plot.position.y + 8), Vector2(open_x, plot.end.y - 8), HIT, 1.2, 4.0)

	# Ø12 mm probe circle resting over the exposed roller top
	var probe_x := (slat_x + float(rx[0])) * 0.5 if end == "rear" else (slat_x + float(rx[1])) * 0.5
	var probe_z := float(rz[1]) + probe_d * 0.5 + 1.0
	var pc: Vector2 = to_px.call(probe_x, probe_z)
	draw_circle(pc, probe_d * 0.5 * sc, Color(TEAL, 0.85))
	draw_arc(pc, probe_d * 0.5 * sc, 0.0, TAU, 24, INK, 1.0, true)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)

	if ov > 0.0:
		_label(172, "SOLID OVERLAP %.1f mm  ·  Top gap %.1f mm" % [ov, float(e["slat_to_obstacle_gap_mm"])], HIT, 11)
		_label(190, "Apron intersects Ø%.0f mm front roller" % float(e["roller_diameter_mm"]), GOLD, 10)
	elif e.get("slat_to_obstacle_gap_mm") == null:
		_label(172, "OPEN DECK END  ·  No front roller apron", HIT, 11)
		_label(190, "Exposed roller %.1f mm  ·  Ø12 mm rod admitted" % float(e["exposed_roller_x_mm"]), TEAL, 10)
	else:
		_label(172, "Top gap %.1f mm  ·  Roller gap %+.1f mm" % [
			float(e["slat_to_obstacle_gap_mm"]), float(e["roller_to_obstacle_gap_mm"])
		], GOLD, 11)
		_label(190, "Exposed %.1f mm  ·  Ø12 mm rod admitted" % float(e["exposed_roller_x_mm"]), TEAL, 10)
	_label(205, str(obs.get("label", "")), MUTED, 10)


func _draw_relief_grate() -> void:
	var gr: Dictionary = fit_data.get("relief_grate", {})
	if not bool(gr.get("present", false)):
		_label(18, "%s  ·  NO REAR RELIEF GRATE" % machine_id.to_upper(), MUTED, 11)
		_label(106, "Uses perforated drainage belt", INK, 11)
		return
	var plen_ov := float(gr.get("plenum_overlap_x_mm", 0.0))
	_label(17, "%s  ·  REAR RELIEF GRATE (X-Z)" % machine_id.to_upper(), HIT if plen_ov > 0.0 else GOLD, 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	draw_rect(plot, Color("101b29"), true)

	var gx: Array = gr["grate_x_mm"]
	var gz: Array = gr["grate_z_mm"]
	var drum_z := float(gr["drum_core_z_max_mm"])
	var flange_z := float(gr["drum_flange_z_max_mm"])
	var x_lo := float(gx[0]) - 22.0
	var x_hi := float(gx[1]) + 22.0
	var z_lo := drum_z - 34.0
	var z_hi := float(gz[1]) + 20.0
	var sc := minf(plot.size.x / (x_hi - x_lo), plot.size.y / (z_hi - z_lo))
	var x_mid := (x_lo + x_hi) * 0.5
	var z_mid := (z_lo + z_hi) * 0.5
	var to_px := func(x_mm: float, z_mm: float) -> Vector2:
		return Vector2(
			plot.get_center().x + (x_mm - x_mid) * sc,
			plot.get_center().y - (z_mm - z_mid) * sc
		)

	# Draw solid grate slab, then carve the 6 modeled slots
	var gp0: Vector2 = to_px.call(float(gx[0]), float(gz[1]))
	var gp1: Vector2 = to_px.call(float(gx[1]), float(gz[0]))
	draw_rect(Rect2(gp0, gp1 - gp0), SLAT, true)
	draw_rect(Rect2(gp0, gp1 - gp0), INK, false, 1.0)
	var slots: Array = gr.get("slot_rectangles_mm", [])
	for s in slots:
		var sp0: Vector2 = to_px.call(float(s[0]), float(gz[1]) + 1.0)
		var sp1: Vector2 = to_px.call(float(s[2]), float(gz[0]) - 1.0)
		draw_rect(Rect2(sp0, sp1 - sp0), Color("101b29"), true)
		# Dashed gold ticks showing DXF nominal width centered on each slot
		var cx := (float(s[0]) + float(s[2])) * 0.5
		var half_dxf := float(gr["dxf_slot_width_x_mm"]) * 0.5
		for edge_x in [cx - half_dxf, cx + half_dxf]:
			var a: Vector2 = to_px.call(edge_x, float(gz[1]) + 4.0)
			var b: Vector2 = to_px.call(edge_x, float(gz[1]) - 3.0)
			draw_line(a, b, GOLD, 1.2)

	# Draw Ø12 mm rod circle centered inside slot #3 to show clearance scale
	if slots.size() >= 3:
		var mid_s: Array = slots[2]
		var rod_x := (float(mid_s[0]) + float(mid_s[2])) * 0.5
		var rc: Vector2 = to_px.call(rod_x, (float(gz[0]) + float(gz[1])) * 0.5)
		draw_circle(rc, 6.0 * sc, Color(TEAL, 0.85))

	# Highlight D01 5.0 mm carbon_plenum_housing overlap on rear grate edge
	if plen_ov > 0.0:
		var pp0: Vector2 = to_px.call(float(gx[0]), float(gz[1]) + 6.0)
		var pp1: Vector2 = to_px.call(float(gx[0]) + plen_ov, float(gz[0]) - 4.0)
		draw_rect(Rect2(pp0, pp1 - pp0), Color(HIT, 0.85), true)

	# Closed potty_gate rotary drum below center of grate
	var d_cx := (float(gx[0]) + float(gx[1])) * 0.5
	var drum_r := 30.0
	var dc: Vector2 = to_px.call(d_cx, drum_z - drum_r + 8.0)
	draw_arc(dc, drum_r * sc, PI * 1.05, PI * 1.95, 24, VIOLET, 2.0, true)
	# Clearance arrow between grate underside and drum core
	var ca: Vector2 = to_px.call(d_cx + 42.0, float(gz[0]))
	var cb: Vector2 = to_px.call(d_cx + 42.0, drum_z)
	draw_line(ca, cb, GOLD, 1.4)
	draw_line(ca + Vector2(-4, 0), ca + Vector2(4, 0), GOLD, 1.2)
	draw_line(cb + Vector2(-4, 0), cb + Vector2(4, 0), GOLD, 1.2)
	# Flange elevation reference dashed line
	var fl_y: float = (to_px.call(d_cx, flange_z)).y
	draw_dashed_line(Vector2(plot.position.x + 6, fl_y), Vector2(plot.end.x - 6, fl_y), AMBER, 1.0, 4.0)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	_label(171, "3D: %d × %.2f mm   vs   DXF: %.1f mm (%+.2f)" % [
		int(gr["slot_count"]), float(gr["slot_width_x_mm"]),
		float(gr["dxf_slot_width_x_mm"]), float(gr["width_delta_vs_dxf_mm"])
	], GOLD, 10)
	_label(188, "Drum core +%.1f mm  ·  Flange +%.1f mm" % [
		float(gr["clearance_to_drum_core_mm"]), float(gr["clearance_to_drum_flange_mm"])
	], TEAL, 10)
	var foot := "Plenum overlaps rear edge by %.1f mm" % plen_ov if plen_ov > 0.0 else "All 6 slots admit Ø12 mm rod & 4 mm blade"
	_label(204, foot, HIT if plen_ov > 0.0 else MUTED, 10)


func _draw_timer_clamp() -> void:
	var tc: Dictionary = fit_data.get("fixture_fits", {}).get("timer_clamp", {})
	if tc.is_empty():
		return
	var status := str(tc.get("status", ""))
	var blocked := status.begins_with("blocked")
	_label(17, "%s  ·  STO TIMER CLAMP FIT" % machine_id.to_upper(), HIT if blocked else TEAL, 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	draw_rect(plot, Color("101b29"), true)
	var fg: Dictionary = tc["fixture_geometry"]
	var jaw := float(fg["jaw_width_mm"])
	var wall := float(fg["wall_thickness_mm"])
	var throat := float(fg["throat_width_mm"])
	var collar_h := float(fg["collar_height_mm"])
	var cands: Array = tc.get("candidates", [])
	var primary: Dictionary = cands[0] if not cands.is_empty() else {}
	var sec_x := float(primary.get("section_mm", [32.0, 32.0])[0])
	var span_z := float(primary.get("clear_span_z_mm", 95.0))

	# Left half: jaw plan (56 x 56 outer, 32 x 32 pocket, 8 mm throat) vs post/wall section
	var left_c := Vector2(plot.position.x + plot.size.x * 0.28, plot.get_center().y + 4)
	var sc_p := 1.45
	var out_r := Rect2(left_c - Vector2(28, 28) * sc_p, Vector2(56, 56) * sc_p)
	var jaw_r := Rect2(left_c - Vector2(jaw, jaw) * 0.5 * sc_p, Vector2(jaw, jaw) * sc_p)
	draw_rect(out_r, Color(BLUE, 0.45), true)
	draw_rect(out_r, BLUE, false, 1.2)
	draw_rect(jaw_r, Color("101b29"), true)
	# 8 mm flex-relief throat exiting +X
	var thr_r := Rect2(Vector2(jaw_r.end.x, left_c.y - throat * 0.5 * sc_p), Vector2(wall * sc_p + 2.0, throat * sc_p))
	draw_rect(thr_r, Color("101b29"), true)
	# Host section inside jaw
	var host_w := minf(sec_x, 42.0) * sc_p
	var host_h := (48.0 if status == "blocked_no_stanchion" else minf(sec_x, 42.0)) * sc_p
	var host_r := Rect2(left_c - Vector2(host_w, host_h) * 0.5, Vector2(host_w, host_h))
	var sec_hit := sec_x > jaw
	draw_rect(host_r, Color(HIT if sec_hit else TEAL, 0.72), true)
	draw_rect(host_r, HIT if sec_hit else INK, false, 1.2)
	draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 6, plot.position.y + 14),
		"Jaw 32 mm · Throat 8 mm", HORIZONTAL_ALIGNMENT_LEFT, 130, 9, MUTED)

	# Right half: vertical elevation bar comparing 95 mm collar height vs clear leg/stanchion span
	var rx := plot.position.x + plot.size.x * 0.74
	var base_y := plot.end.y - 16.0
	var max_h_mm := maxf(collar_h, minf(span_z, 140.0))
	var sc_z := 86.0 / max_h_mm
	var col_h_px := collar_h * sc_z
	var sp_h_px := minf(span_z, 140.0) * sc_z
	var h_hit := span_z < collar_h
	draw_rect(Rect2(rx - 26, base_y - sp_h_px, 22, sp_h_px), Color(SLAT, 0.75), true)
	draw_rect(Rect2(rx - 26, base_y - sp_h_px, 22, sp_h_px), INK, false, 1.0)
	draw_rect(Rect2(rx + 4, base_y - col_h_px, 22, col_h_px), Color(HIT if h_hit else BLUE, 0.75), true)
	draw_rect(Rect2(rx + 4, base_y - col_h_px, 22, col_h_px), HIT if h_hit else BLUE, false, 1.2)
	if h_hit:
		var cap_y := base_y - sp_h_px
		draw_dashed_line(Vector2(rx - 30, cap_y), Vector2(rx + 30, cap_y), HIT, 1.4, 3.0)
	draw_string(ThemeDB.fallback_font, Vector2(rx - 38, plot.position.y + 14),
		"Span %.0f vs 95 mm" % span_z, HORIZONTAL_ALIGNMENT_CENTER, 80, 9, HIT if h_hit else MUTED)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	if status == "blocked_span_shortfall":
		_label(172, "BLOCKED  ·  Clear leg span 92.0 < 95.0 mm", HIT, 11)
		_label(190, "Short by 3.0 mm on rear (28 mm) & front (32 mm) legs", GOLD, 10)
	elif status == "blocked_no_stanchion":
		_label(172, "BLOCKED  ·  38.0 mm arch wall > 32.0 mm jaw", HIT, 11)
		_label(190, "No square stanchions on acoustic booth shell", GOLD, 10)
	elif status == "conditional_shim_and_end_thread":
		_label(172, "Front 30 mm (+2 mm shim) · Rear 28 mm (+4 mm)", AMBER, 11)
		_label(190, "8 mm throat requires end-threading before rail", MUTED, 10)
	elif status == "shim_fit_end_thread":
		_label(172, "Front 28 mm + 4 mm shim  ·  41 mm to guard", TEAL, 11)
		_label(190, "8 mm throat requires end-threading before top rail", MUTED, 10)
	else:
		_label(172, "Front 32 mm direct fit  ·  Mid post hits guard", TEAL, 11)
		_label(190, "8 mm throat requires end-threading before arch", MUTED, 10)
	_label(205, "Static CAD check · hardware unmeasured", MUTED, 9)


func _draw_pedal_adapter() -> void:
	var pa: Dictionary = fit_data.get("fixture_fits", {}).get("pedal_adapter", {})
	if not bool(pa.get("applicable", false)):
		_label(18, "%s  ·  PEDAL ADAPTER NOT ASSIGNED" % machine_id.to_upper(), MUTED, 11)
		_label(100, "Assigned only to D05 (0 W mechanical pedal)", INK, 11)
		_label(122, "Powered machines use timer clamp for CTP-01", MUTED, 10)
		return
	_label(17, "D05  ·  PEDAL ADAPTER vs CHEEK (Y-Z)", HIT, 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	draw_rect(plot, Color("101b29"), true)

	var tr: Dictionary = pa["treadle_bounds_mm"]
	var cr: Dictionary = pa["crank_arm_bounds_mm"]
	var ty0 := float(tr["y_mm"][0])
	var ty1 := float(tr["y_mm"][1])
	var tz0 := float(tr["z_mm"][0])
	var tz1 := float(tr["z_mm"][1])
	var cheek_y := float(pa["birch_cheek_outer_y_mm"])
	var wall := float(pa["fixture_geometry"]["wall_thickness_mm"])
	var saddle_w := float(pa["fixture_geometry"]["saddle_width_mm"])
	var pin_z: Array = pa["pin_bore_z_seated_mm"]

	var y_lo := ty0 - 28.0
	var y_hi := cheek_y + 24.0
	var z_lo := tz0 - 16.0
	var z_hi := tz1 + 36.0
	var sc := minf(plot.size.x / (y_hi - y_lo), plot.size.y / (z_hi - z_lo))
	var y_mid := (y_lo + y_hi) * 0.5
	var z_mid := (z_lo + z_hi) * 0.5
	var to_px := func(y_mm: float, z_mm: float) -> Vector2:
		return Vector2(
			plot.get_center().x + (y_mm - y_mid) * sc,
			plot.get_center().y - (z_mm - z_mid) * sc
		)

	# Birch cheek solid (Y = -311..-293)
	var ch0: Vector2 = to_px.call(cheek_y, z_hi - 4.0)
	var ch1: Vector2 = to_px.call(cheek_y + 18.0, z_lo + 4.0)
	draw_rect(Rect2(ch0, ch1 - ch0), Color(AMBER, 0.45), true)
	draw_rect(Rect2(ch0, ch1 - ch0), AMBER, false, 1.2)

	# Treadle (36 x 24 x 14 mm)
	var tp0: Vector2 = to_px.call(ty0, tz1)
	var tp1: Vector2 = to_px.call(ty1, tz0)
	draw_rect(Rect2(tp0, tp1 - tp0), SLAT, true)
	draw_rect(Rect2(tp0, tp1 - tp0), INK, false, 1.2)

	# Crank arm entering behind treadle
	var cp0: Vector2 = to_px.call(float(cr["y_mm"][0]), float(cr["z_mm"][1]))
	var cp1: Vector2 = to_px.call(float(cr["y_mm"][1]), float(cr["z_mm"][0]))
	draw_rect(Rect2(cp0, cp1 - cp0), Color(VIOLET, 0.65), true)
	draw_rect(Rect2(cp0, cp1 - cp0), VIOLET, false, 1.0)

	# Flush-shifted 64 mm U-saddle (inboard pocket face flush against ty1 -> inboard wall ty1..ty1+12)
	var u_y1 := ty1 + wall
	var u_y0 := u_y1 - saddle_w
	var u_z0 := tz0 - 12.0
	var u_z1 := u_z0 + 46.0
	# Outer -Y wall, bottom floor, inboard +Y wall
	for part_box in [
		[u_y0, u_y0 + wall, u_z0, u_z1],
		[u_y0, u_y1, u_z0, tz0],
		[ty1, u_y1, u_z0, u_z1],
	]:
		var b0: Vector2 = to_px.call(part_box[0], part_box[3])
		var b1: Vector2 = to_px.call(part_box[1], part_box[2])
		var r := Rect2(b0, b1 - b0).intersection(plot)
		if r.has_area():
			draw_rect(r, Color(BLUE, 0.48), true)
			draw_rect(r, BLUE, false, 1.2)

	# Overlap of inboard wall (ty1..u_y1) into birch cheek (cheek_y..cheek_y+18)
	var ov0: Vector2 = to_px.call(cheek_y, u_z1)
	var ov1: Vector2 = to_px.call(u_y1, u_z0)
	var ovr := Rect2(ov0, ov1 - ov0).intersection(plot)
	if ovr.has_area():
		draw_rect(ovr, Color(HIT, 0.85), true)

	# Overhead Ø10 mm locking pin dashed band
	var pin_y0: float = (to_px.call(0.0, float(pin_z[1]))).y
	var pin_y1: float = (to_px.call(0.0, float(pin_z[0]))).y
	draw_rect(Rect2(plot.position.x + 10, pin_y0, plot.size.x - 20, pin_y1 - pin_y0), Color(HIT, 0.24), true)
	draw_dashed_line(Vector2(plot.position.x + 10, (pin_y0 + pin_y1) * 0.5),
		Vector2(plot.end.x - 10, (pin_y0 + pin_y1) * 0.5), GOLD, 1.2, 4.0)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	_label(171, "Cheek gap %.1f mm  vs  %.0f mm wall  →  %.1f mm overlap" % [
		float(pa["treadle_to_cheek_gap_mm"]), wall, float(pa["min_cheek_overlap_mm"])
	], HIT, 10)
	_label(188, "Centered overlap %.1f mm · Crank hits -X wall & pin" % float(pa["centered_cheek_overlap_mm"]), GOLD, 10)
	_label(204, "3D treadle 36×24×14 mm · U-saddle 64 mm wide", MUTED, 9)


func _draw_plenum_shroud() -> void:
	var ps: Dictionary = fit_data.get("fixture_fits", {}).get("plenum_shroud", {})
	if ps.is_empty():
		return
	var status := str(ps.get("status", ""))
	var blocked := status.begins_with("blocked")
	var guard_hit := bool(ps.get("guard_intersects_plenum", false))
	var bulk_hit := bool(ps.get("bulkhead_obstructs_port", false))
	_label(17, "%s  ·  CTP-05 TRACER SHROUD (%s)" % [machine_id.to_upper(), str(ps.get("port_face", ""))],
		HIT if blocked else (AMBER if guard_hit or bulk_hit else TEAL), 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	draw_rect(plot, Color("101b29"), true)

	var face: Array = ps["plenum_face_mm"]
	var port_d := float(ps["port_diameter_mm"])
	var sh_out := float(ps["fixture_geometry"]["outer_x_mm"])
	var sh_ap := float(ps["fixture_geometry"]["aperture_x_mm"])
	var max_w := maxf(float(face[0]), sh_out) + 48.0
	var max_h := maxf(float(face[1]), sh_out) + 32.0
	var sc := minf(plot.size.x / max_w, plot.size.y / max_h)
	var c := plot.get_center()

	# Plenum housing face
	var f_sz := Vector2(float(face[0]), float(face[1])) * sc
	var f_rect := Rect2(c - f_sz * 0.5, f_sz)
	draw_rect(f_rect, Color(SLAT, 0.55), true)
	draw_rect(f_rect, INK, false, 1.1)

	# Port circle
	var port_bad := port_d > sh_ap
	draw_circle(c, port_d * 0.5 * sc, Color(HIT if port_bad else BLUE, 0.45))
	draw_arc(c, port_d * 0.5 * sc, 0.0, TAU, 36, HIT if port_bad else BLUE, 1.6, true)

	# Shroud 256 mm outer flange & 220 mm inner aperture
	var out_r := Rect2(c - Vector2(sh_out, sh_out) * 0.5 * sc, Vector2(sh_out, sh_out) * sc)
	var ap_r := Rect2(c - Vector2(sh_ap, sh_ap) * 0.5 * sc, Vector2(sh_ap, sh_ap) * sc)
	draw_rect(out_r, Color(VIOLET, 0.22), true)
	draw_rect(out_r, VIOLET, false, 1.5)
	draw_rect(ap_r, HIT if port_bad else TEAL, false, 1.6)

	# Splash-guard slice indicator bar across plenum when guard intersects plenum in CAD
	if guard_hit:
		var gy := c.y - 16.0 if machine_id != "d05" else c.y
		draw_rect(Rect2(plot.position.x + 8, gy - 3, plot.size.x - 16, 6), Color(HIT, 0.78), true)
		draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 10, gy - 6),
			"Rear splash guard slices plenum (%.0f mm)" % float(ps.get("guard_overlap_z_mm", 0.0)),
			HORIZONTAL_ALIGNMENT_LEFT, plot.size.x - 20, 9, HIT)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	if machine_id == "d04":
		_label(171, "BLOCKED  ·  Port Ø%.0f mm > %.0f mm aperture (%+.0f mm)" % [port_d, sh_ap, float(ps["aperture_margin_mm"])], HIT, 10)
		_label(188, "Shares rooftop turret with LOUV1 fail-open louver", GOLD, 10)
	elif machine_id == "d05":
		_label(171, "Rear wall gap %.1f mm (vs 170 mm depth)" % float(ps["rear_wall_gap_mm"]), HIT, 10)
		_label(188, "Top overhang %.0f mm · Rear guard slices chimney" % float(ps["top_overhang_x_mm"]), GOLD, 10)
	elif bulk_hit:
		_label(171, "Port Ø%.0f mm clears aperture (%+.0f mm)" % [port_d, float(ps["aperture_margin_mm"])], TEAL, 10)
		_label(188, "Rear bulkhead blocks -X port · Guard slices plenum", AMBER, 10)
	elif guard_hit:
		_label(171, "Port Ø%.0f mm clears aperture (%+.0f mm)" % [port_d, float(ps["aperture_margin_mm"])], TEAL, 10)
		_label(188, "Rear splash guard slices plenum in CAD (%.0f mm)" % float(ps["guard_overlap_z_mm"]), AMBER, 10)
	else:
		_label(171, "Port Ø%.0f mm clears %.0f mm aperture (%+.0f mm)" % [port_d, sh_ap, float(ps["aperture_margin_mm"])], TEAL, 10)
		_label(188, "Face %.0f × %.0f mm · Zero splash-guard overlap" % [float(face[0]), float(face[1])], GOLD, 10)
	_label(204, "Shroud 256 mm flange / 220 mm aperture · unmeasured", MUTED, 9)
