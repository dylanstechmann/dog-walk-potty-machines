class_name ZoneFitDiagram
extends Control
## Native _draw() 2D cross-section & plan diagram for CTP zone and fixture-fit
## inspection across D01-D05 (roller aprons, rear relief grates,
## sto_drop_timer_mount, pedal_abuse_load_adapter, smoke_tracer_plenum_shroud).

const BG := Color("0a111c")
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
	if mode == new_mode and machine_id == mid and is_same(fit_data, fit):
		return
	mode = new_mode
	machine_id = mid
	fit_data = fit
	queue_redraw()


func _label(y: float, text: String, tint: Color = INK, fsize: int = 11) -> void:
	draw_string(ThemeDB.fallback_font, Vector2(4, y), text, HORIZONTAL_ALIGNMENT_CENTER, size.x - 8, fsize, tint)


static func _plot_transform(plot: Rect2, x_lo: float, x_hi: float, z_lo: float, z_hi: float) -> Dictionary:
	return {
		"sc": minf(plot.size.x / maxf(x_hi - x_lo, 1.0), plot.size.y / maxf(z_hi - z_lo, 1.0)),
		"x_mid": (x_lo + x_hi) * 0.5,
		"z_mid": (z_lo + z_hi) * 0.5,
		"center": plot.get_center(),
	}


static func _to_px(xf: Dictionary, x_mm: float, z_mm: float) -> Vector2:
	var sc: float = xf["sc"]
	var center: Vector2 = xf["center"]
	return Vector2(
		center.x + (x_mm - float(xf["x_mid"])) * sc,
		center.y - (z_mm - float(xf["z_mid"])) * sc
	)


static func _clip_segment_to_rect(p0: Vector2, p1: Vector2, rect: Rect2) -> PackedVector2Array:
	## Exact Liang-Barsky parametric segment clipping against axis-aligned Rect2.
	var dx := p1.x - p0.x
	var dy := p1.y - p0.y
	var t0 := 0.0
	var t1 := 1.0
	var checks := [
		[-dx, p0.x - rect.position.x],
		[dx, rect.end.x - p0.x],
		[-dy, p0.y - rect.position.y],
		[dy, rect.end.y - p0.y],
	]
	for pair in checks:
		var p: float = pair[0]
		var q: float = pair[1]
		if absf(p) < 1e-9:
			if q < 0.0:
				return PackedVector2Array()
		else:
			var r := q / p
			if p < 0.0:
				if r > t1:
					return PackedVector2Array()
				if r > t0:
					t0 = r
			else:
				if r < t0:
					return PackedVector2Array()
				if r < t1:
					t1 = r
	var c0 := Vector2(p0.x + t0 * dx, p0.y + t0 * dy)
	var c1 := Vector2(p0.x + t1 * dx, p0.y + t1 * dy)
	if c0.distance_to(c1) <= 0.5:
		return PackedVector2Array()
	return PackedVector2Array([c0, c1])


static func grate_thickness_delta(gr: Dictionary) -> float:
	return float(gr.get(
		"thickness_delta_vs_dxf_mm",
		float(gr.get("grate_thickness_mm", 0.0)) - float(gr.get("dxf_thickness_mm", gr.get("grate_thickness_mm", 0.0)))
	))


static func grate_dxf_match(gr: Dictionary) -> bool:
	if gr.has("dxf_match"):
		return bool(gr["dxf_match"])
	return (
		float(gr.get("plenum_overlap_x_mm", 0.0)) == 0.0
		and int(gr.get("slot_count", 0)) == int(gr.get("dxf_slot_count", 0))
		and absf(float(gr.get("width_delta_vs_dxf_mm", 0.0))) < 1e-6
		and absf(float(gr.get("span_delta_vs_dxf_mm", 0.0))) < 1e-6
		and absf(grate_thickness_delta(gr)) < 1e-6
	)


func _draw() -> void:
	if size.x < 32.0 or size.y < 160.0 or mode.is_empty() or fit_data.is_empty():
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
	var cor_clr_raw = e.get("slat_corner_clearance_mm", null)
	var wrap_hit := cor_clr_raw != null and float(cor_clr_raw) < 0.0
	var admits := bool(e.get("admits_12mm_probe", true))
	var obs: Dictionary = e.get("nearest_obstacle", {})
	var obs_x = obs.get("x_mm", null)
	var obs_z = obs.get("z_mm", null)
	var prof_segs: Array = obs.get("profile_segments_xz_mm", [])
	_label(17, title, HIT if (ov > 0.0 or wrap_hit) else (TEAL if not admits else GOLD), 11)

	var plot := Rect2(12, 26, size.x - 24, 128)
	var geom_plot := Rect2(plot.position.x, plot.position.y + 16.0, plot.size.x, plot.size.y - 16.0)
	draw_rect(plot, Color("101b29"), true)

	var rx: Array = e["roller_x_mm"]
	var rz: Array = e["roller_z_mm"]
	var slat_x := float(e["slat_edge_x_mm"])
	var slat_z := float(e["slat_top_z_mm"])
	var probe_d := float(ap.get("probe_diameter_mm", 12.0))
	var r_cx := (float(rx[0]) + float(rx[1])) * 0.5
	var r_cz := (float(rz[0]) + float(rz[1])) * 0.5
	var r_rad := float(e["roller_diameter_mm"]) * 0.5

	# Compute local X/Z bounds tightly framing outermost slat, roller cylinder, and apron hood
	var x_lo := minf(float(rx[0]) - 22.0, slat_x - 36.0)
	var x_hi := maxf(float(rx[1]) + 22.0, slat_x + 36.0)
	if obs_x != null:
		x_lo = minf(x_lo, maxf(float(obs_x[0]), float(rx[0]) - 46.0))
		x_hi = maxf(x_hi, minf(float(obs_x[1]), float(rx[1]) + 46.0))
	var pad_x := 12.0
	x_lo -= pad_x
	x_hi += pad_x
	var z_lo := float(rz[0]) - 14.0
	var z_hi := maxf(slat_z, float(rz[1])) + 28.0

	var xf := _plot_transform(geom_plot, x_lo, x_hi, z_lo, z_hi)
	var sc: float = xf["sc"]

	# Outermost slat block (14 mm thick)
	var s_a := slat_x if end == "rear" else slat_x - 35.0
	var s_b := slat_x + 35.0 if end == "rear" else slat_x
	var sp0: Vector2 = _to_px(xf, s_a, slat_z)
	var sp1: Vector2 = _to_px(xf, s_b, slat_z - 14.0)
	var srect := Rect2(sp0, sp1 - sp0).intersection(geom_plot)
	if srect.has_area():
		draw_rect(srect, SLAT, true)
		draw_rect(srect, INK, false, 1.0)

	# Roller circle + moving-slat corner sweep arc (R_corner)
	var rc: Vector2 = _to_px(xf, r_cx, r_cz)
	draw_circle(rc, r_rad * sc, Color(BLUE, 0.35))
	draw_arc(rc, r_rad * sc, 0.0, TAU, 36, BLUE, 1.6, true)
	var slat_cor_r := float(e.get("slat_corner_radius_mm", 0.0))
	if slat_cor_r > r_rad:
		draw_arc(rc, slat_cor_r * sc, 0.0, TAU, 40, Color(HIT if wrap_hit else TEAL, 0.45), 1.0, true)

	# Exact 2D Y=0 cross-section segments of the roller apron hood / obstacle (Liang-Barsky clipped),
	# with Wave 18 v1 bounding-box fallback when profile_segments_xz_mm is absent.
	if not prof_segs.is_empty():
		var col := HIT if (ov > 0.0 or wrap_hit) else (VIOLET if not admits else AMBER)
		for seg in prof_segs:
			var p0: Vector2 = _to_px(xf, float(seg[0]), float(seg[1]))
			var p1: Vector2 = _to_px(xf, float(seg[2]), float(seg[3]))
			var clipped := _clip_segment_to_rect(p0, p1, geom_plot)
			if clipped.size() == 2:
				draw_line(clipped[0], clipped[1], col, 2.0, true)
	elif obs_x != null and obs_z != null:
		var op0: Vector2 = _to_px(xf, float(obs_x[0]), float(obs_z[1]))
		var op1: Vector2 = _to_px(xf, float(obs_x[1]), float(obs_z[0]))
		var orect := Rect2(op0, op1 - op0).intersection(geom_plot)
		if orect.has_area():
			var ocol := HIT if (ov > 0.0 or wrap_hit) else (VIOLET if not admits else AMBER)
			draw_rect(orect, Color(ocol, 0.45), true)
			draw_rect(orect, ocol, false, 1.4)
	else:
		var open_x: float = (_to_px(xf, float(rx[1]) + 18.0, slat_z)).x
		draw_dashed_line(Vector2(open_x, geom_plot.position.y + 4), Vector2(open_x, geom_plot.end.y - 6), HIT, 1.2, 4.0)

	# Ø12 mm probe circle: sits blocked outside the above-slat entry gap when covered, or over exposed roller when admitted
	var probe_x: float
	var probe_z: float
	if not admits and e.get("slat_to_obstacle_gap_mm") != null:
		probe_x = slat_x + probe_d * 0.55 if end == "rear" else slat_x - probe_d * 0.55
		probe_z = slat_z + probe_d * 0.5 + 1.0
	else:
		probe_x = (slat_x + float(rx[0])) * 0.5 if end == "rear" else (slat_x + float(rx[1])) * 0.5
		probe_z = float(rz[1]) + probe_d * 0.5 + 1.0
	var pc: Vector2 = _to_px(xf, probe_x, probe_z)
	draw_circle(pc, probe_d * 0.5 * sc, Color(TEAL if (not admits and not wrap_hit) else GOLD, 0.85))
	draw_arc(pc, probe_d * 0.5 * sc, 0.0, TAU, 24, INK, 1.0, true)
	draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 6, plot.position.y + 12),
		"Blue: roller · Violet: hood · Ø%.0f probe" % probe_d, HORIZONTAL_ALIGNMENT_LEFT, plot.size.x - 12, 9, MUTED)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)

	if ov > 0.0:
		_label(172, "SOLID OVERLAP %.1f mm  ·  Entry gap %.1f mm" % [ov, float(e["slat_to_obstacle_gap_mm"])], HIT, 11)
		_label(190, "Apron intersects Ø%.0f mm roller" % float(e["roller_diameter_mm"]), GOLD, 10)
	elif e.get("slat_to_obstacle_gap_mm") == null:
		_label(172, "OPEN DECK END  ·  No roller apron", HIT, 11)
		_label(190, "Exposed roller %.1f mm  ·  Ø12 mm rod admitted" % float(e["exposed_roller_x_mm"]), GOLD, 10)
	elif wrap_hit:
		_label(172, "SLAT WRAP CONFLICT  ·  Corner %+.2f mm" % float(cor_clr_raw), HIT, 11)
		_label(190, "Moving slat envelope hits apron (entry %.1f mm)" % float(e["slat_to_obstacle_gap_mm"]), GOLD, 10)
	elif not admits:
		var cor_clr := float(cor_clr_raw) if cor_clr_raw != null else 0.0
		_label(172, "COVERED  ·  Entry gap %.1f mm (< 12 mm probe)" % float(e["slat_to_obstacle_gap_mm"]), TEAL, 11)
		_label(190, "Slat corner %+.1f mm · Roller %+.1f mm · 0.0 mm overlap" % [cor_clr, float(e["roller_to_obstacle_gap_mm"])], GOLD, 10)
	else:
		_label(172, "Entry gap %.1f mm  ·  Roller clr %+.1f mm" % [
			float(e["slat_to_obstacle_gap_mm"]), float(e["roller_to_obstacle_gap_mm"])
		], GOLD, 11)
		_label(190, "Exposed %.1f mm  ·  Ø12 mm rod admitted" % float(e["exposed_roller_x_mm"]), AMBER, 10)
	_label(205, str(obs.get("label", "")), MUTED, 10)


func _draw_relief_grate() -> void:
	var gr: Dictionary = fit_data.get("relief_grate", {})
	if not bool(gr.get("present", false)):
		_label(18, "%s  ·  NO REAR RELIEF GRATE" % machine_id.to_upper(), MUTED, 11)
		_label(106, "Uses perforated drainage belt", INK, 11)
		return
	var plen_ov := float(gr.get("plenum_overlap_x_mm", 0.0))
	var dw := float(gr.get("width_delta_vs_dxf_mm", 0.0))
	var ds := float(gr.get("span_delta_vs_dxf_mm", 0.0))
	var dt := grate_thickness_delta(gr)
	var matched := grate_dxf_match(gr)
	_label(17, "%s  ·  REAR RELIEF GRATE (X-Z)" % machine_id.to_upper(), HIT if plen_ov > 0.0 else (TEAL if matched else GOLD), 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	var geom_plot := Rect2(plot.position.x, plot.position.y + 16.0, plot.size.x, plot.size.y - 16.0)
	draw_rect(plot, Color("101b29"), true)

	var gx: Array = gr["grate_x_mm"]
	var gz: Array = gr["grate_z_mm"]
	var drum_z := float(gr["drum_core_z_max_mm"])
	var flange_z := float(gr["drum_flange_z_max_mm"])
	var x_lo := float(gx[0]) - 22.0
	var x_hi := float(gx[1]) + 22.0
	var z_lo := drum_z - 34.0
	var z_hi := float(gz[1]) + 16.0
	var xf := _plot_transform(geom_plot, x_lo, x_hi, z_lo, z_hi)
	var sc: float = xf["sc"]

	# Draw solid grate slab, then carve the 6 modeled slots
	var gp0: Vector2 = _to_px(xf, float(gx[0]), float(gz[1]))
	var gp1: Vector2 = _to_px(xf, float(gx[1]), float(gz[0]))
	var gthick_px := maxf(gp1.y - gp0.y, 4.0)
	draw_rect(Rect2(gp0, Vector2(gp1.x - gp0.x, gthick_px)), SLAT, true)
	draw_rect(Rect2(gp0, Vector2(gp1.x - gp0.x, gthick_px)), INK, false, 1.0)
	var slots: Array = gr.get("slot_rectangles_mm", [])
	for s in slots:
		var sp0: Vector2 = _to_px(xf, float(s[0]), float(gz[1]) + 1.0)
		var sp1: Vector2 = _to_px(xf, float(s[2]), float(gz[0]) - 1.0)
		draw_rect(Rect2(sp0, Vector2(sp1.x - sp0.x, maxf(sp1.y - sp0.y, gthick_px + 2.0))), Color("101b29"), true)
		var cx := (float(s[0]) + float(s[2])) * 0.5
		var half_dxf := float(gr["dxf_slot_width_x_mm"]) * 0.5
		for edge_x in [cx - half_dxf, cx + half_dxf]:
			var a: Vector2 = _to_px(xf, edge_x, float(gz[1]) + 4.0)
			var b: Vector2 = _to_px(xf, edge_x, float(gz[1]) - 3.0)
			draw_line(a, b, TEAL if matched else GOLD, 1.2)

	# Draw Ø12 mm rod circle centered inside slot #3 to show clearance scale
	if slots.size() >= 3:
		var mid_s: Array = slots[2]
		var rod_x := (float(mid_s[0]) + float(mid_s[2])) * 0.5
		var rc: Vector2 = _to_px(xf, rod_x, (float(gz[0]) + float(gz[1])) * 0.5)
		draw_circle(rc, 6.0 * sc, Color(TEAL, 0.85))

	if plen_ov > 0.0:
		var pp0: Vector2 = _to_px(xf, float(gx[0]), float(gz[1]) + 6.0)
		var pp1: Vector2 = _to_px(xf, float(gx[0]) + plen_ov, float(gz[0]) - 4.0)
		draw_rect(Rect2(pp0, pp1 - pp0), Color(HIT, 0.85), true)

	# Closed potty_gate rotary drum below center of grate (crown tangent to true drum_z)
	var d_cx := (float(gx[0]) + float(gx[1])) * 0.5
	var drum_r := 30.0
	var dc: Vector2 = _to_px(xf, d_cx, drum_z - drum_r)
	draw_arc(dc, drum_r * sc, PI * 1.05, PI * 1.95, 24, VIOLET, 2.0, true)
	var ca: Vector2 = _to_px(xf, d_cx + 42.0, float(gz[0]))
	var cb: Vector2 = _to_px(xf, d_cx + 42.0, drum_z)
	draw_line(ca, cb, GOLD, 1.4)
	draw_line(ca + Vector2(-4, 0), ca + Vector2(4, 0), GOLD, 1.2)
	draw_line(cb + Vector2(-4, 0), cb + Vector2(4, 0), GOLD, 1.2)
	var fl_y: float = (_to_px(xf, d_cx, flange_z)).y
	draw_dashed_line(Vector2(plot.position.x + 6, fl_y), Vector2(plot.end.x - 6, fl_y), AMBER, 1.0, 4.0)
	draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 6, plot.position.y + 12),
		"Violet: drum · Amber: flange · Teal: Ø12", HORIZONTAL_ALIGNMENT_LEFT, plot.size.x - 12, 9, MUTED)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	_label(171, "3D: %d × %.1f × %.0f mm  %s  DXF (%+.2f / %+.0f)" % [
		int(gr["slot_count"]), float(gr["slot_width_x_mm"]), float(gr["slot_span_y_mm"]),
		"=" if matched else "vs", dw, ds
	], TEAL if matched else GOLD, 10)
	_label(188, "Drum core +%.1f mm  ·  Flange +%.1f mm" % [
		float(gr["clearance_to_drum_core_mm"]), float(gr["clearance_to_drum_flange_mm"])
	], GOLD, 10)
	var foot := "Plenum overlaps rear edge by %.1f mm" % plen_ov if plen_ov > 0.0 else (
		"0.0 mm plenum overlap · %.0f mm 304 SS DXF match" % float(gr["grate_thickness_mm"])
		if matched else "DXF delta: thick %+.1f mm · slots %d vs %d" % [dt, int(gr["slot_count"]), int(gr["dxf_slot_count"])]
	)
	_label(204, foot, HIT if plen_ov > 0.0 else (MUTED if matched else AMBER), 10)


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
	var outer := float(fg["outer_width_mm"])
	var jaw := float(fg["jaw_width_mm"])
	var wall := float(fg["wall_thickness_mm"])
	var throat := float(fg["throat_width_mm"])
	var collar_h := float(fg["collar_height_mm"])
	var cands: Array = tc.get("candidates", [])
	var primary: Dictionary = cands[0] if not cands.is_empty() else {}
	var sec_x := float(primary.get("section_mm", [32.0, 32.0])[0])
	var span_z := float(primary.get("clear_span_z_mm", 92.0))
	var shim := float(primary.get("shim_needed_mm", 0.0))

	# Left half: open-throat C-clamp plan (outer x outer, jaw pocket, full open throat) vs host section
	var left_c := Vector2(plot.position.x + plot.size.x * 0.28, plot.get_center().y + 5)
	var sc_p := 1.25
	var out_r := Rect2(left_c - Vector2(outer, outer) * 0.5 * sc_p, Vector2(outer, outer) * sc_p)
	var jaw_r := Rect2(left_c - Vector2(jaw, jaw) * 0.5 * sc_p, Vector2(jaw, jaw) * sc_p)
	draw_rect(out_r, Color(BLUE, 0.45), true)
	draw_rect(out_r, BLUE, false, 1.2)
	draw_rect(jaw_r, Color("101b29"), true)
	# Open side-entry throat exiting -X (or legacy slit)
	var thr_r := Rect2(
		Vector2(out_r.position.x - 1.0, left_c.y - throat * 0.5 * sc_p),
		Vector2(wall * sc_p + 2.0, throat * sc_p)
	)
	draw_rect(thr_r, Color("101b29"), true)
	# Host post/wall section inside jaw (D04 continuous 38 mm jamb wall extends horizontally out the open -X throat)
	var host_r: Rect2
	if machine_id == "d04":
		var wall_h := minf(sec_x, 42.0) * sc_p
		var wall_left := maxf(plot.position.x + 8.0, out_r.position.x - 16.0)
		host_r = Rect2(Vector2(wall_left, left_c.y - wall_h * 0.5), Vector2(jaw_r.end.x - wall_left, wall_h))
	else:
		var host_dim := minf(sec_x, 42.0) * sc_p
		host_r = Rect2(left_c - Vector2(host_dim, host_dim) * 0.5, Vector2(host_dim, host_dim))
	var sec_hit := sec_x > jaw
	draw_rect(host_r, Color(HIT if sec_hit else TEAL, 0.72), true)
	draw_rect(host_r, HIT if sec_hit else INK, false, 1.2)
	draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 6, plot.position.y + 14),
		"C-jaw %.0f · Throat %.0f mm" % [jaw, throat], HORIZONTAL_ALIGNMENT_LEFT, 136, 9, MUTED)

	# Right half: vertical elevation bar comparing collar height vs clear leg/stanchion/portal span
	var rx := plot.position.x + plot.size.x * 0.75
	var base_y := plot.end.y - 18.0
	var max_h_mm := maxf(maxf(collar_h, minf(span_z, 140.0)), 1.0)
	var sc_z := 80.0 / max_h_mm
	var col_h_px := collar_h * sc_z
	var sp_h_px := minf(span_z, 140.0) * sc_z
	var h_hit := span_z < collar_h
	draw_rect(Rect2(rx - 26, base_y - sp_h_px, 22, sp_h_px), Color(SLAT, 0.75), true)
	draw_rect(Rect2(rx - 26, base_y - sp_h_px, 22, sp_h_px), INK, false, 1.0)
	if span_z > 140.0:
		var brk_y := base_y - sp_h_px * 0.55
		draw_line(Vector2(rx - 28, brk_y + 3), Vector2(rx - 2, brk_y - 3), BG, 3.0)
		draw_line(Vector2(rx - 28, brk_y + 3), Vector2(rx - 2, brk_y - 3), GOLD, 1.1)
	draw_rect(Rect2(rx + 4, base_y - col_h_px, 22, col_h_px), Color(HIT if h_hit else TEAL, 0.75), true)
	draw_rect(Rect2(rx + 4, base_y - col_h_px, 22, col_h_px), HIT if h_hit else TEAL, false, 1.2)
	if h_hit:
		var cap_y := base_y - sp_h_px
		draw_dashed_line(Vector2(rx - 30, cap_y), Vector2(rx + 30, cap_y), HIT, 1.4, 3.0)
	draw_string(ThemeDB.fallback_font, Vector2(rx - 40, plot.position.y + 14),
		"Span %.0f vs %.0f mm" % [span_z, collar_h], HORIZONTAL_ALIGNMENT_CENTER, 84, 9, HIT if h_hit else TEAL)
	draw_string(ThemeDB.fallback_font, Vector2(rx - 28, plot.end.y - 4), "Span", HORIZONTAL_ALIGNMENT_CENTER, 26, 9, MUTED)
	draw_string(ThemeDB.fallback_font, Vector2(rx + 2, plot.end.y - 4), "Clamp", HORIZONTAL_ALIGNMENT_CENTER, 28, 9, MUTED)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	if status == "side_entry_fit_with_shim":
		_label(172, "SIDE-ENTRY · %.0f mm + %.0f mm shim" % [sec_x, shim], TEAL, 10)
		var ggap = primary.get("guard_gap_mm", null)
		var line2 := "Span %.0f >= %.0f mm · Clears guard by %.0f mm" % [span_z, collar_h, float(ggap)] if ggap != null else "Span %.0f >= %.0f mm (+%.0f mm vertical margin)" % [span_z, collar_h, span_z - collar_h]
		_label(190, line2, GOLD, 10)
	elif status == "blocked_span_shortfall":
		_label(172, "BLOCKED  ·  Clear span %.1f < %.1f mm" % [span_z, collar_h], HIT, 11)
		_label(190, "Short by %.1f mm" % (collar_h - span_z), GOLD, 10)
	elif status == "blocked_no_stanchion":
		_label(172, "BLOCKED  ·  %.1f mm wall > %.1f mm jaw" % [sec_x, jaw], HIT, 11)
		_label(190, "No compatible mounting stanchion", GOLD, 10)
	elif status == "blocked_guard_interference":
		_label(172, "BLOCKED  ·  Guard gap %.1f < %.1f mm wall" % [float(primary.get("guard_gap_mm", 0.0)), wall], HIT, 10)
		_label(190, "Clamp wall conflicts with splash guard", GOLD, 10)
	else:
		_label(172, "Host %.0f mm · Jaw %.0f mm · Throat %.0f mm" % [sec_x, jaw, throat], AMBER, 10)
		_label(190, str(primary.get("location", "")), MUTED, 10)
	_label(205, "Static CAD check · hardware unmeasured", MUTED, 9)


func _draw_pedal_adapter() -> void:
	var pa: Dictionary = fit_data.get("fixture_fits", {}).get("pedal_adapter", {})
	if not bool(pa.get("applicable", false)):
		_label(18, "%s  ·  PEDAL ADAPTER NOT ASSIGNED" % machine_id.to_upper(), MUTED, 11)
		_label(100, "Assigned only to D05 (0 W mechanical pedal)", INK, 11)
		_label(122, "Powered machines use timer clamp for CTP-01", MUTED, 10)
		return
	var blocked := str(pa.get("status", "")).begins_with("blocked")
	_label(17, "D05  ·  PEDAL ADAPTER vs CHEEK (Y-Z)", HIT if blocked else TEAL, 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	var geom_plot := Rect2(plot.position.x, plot.position.y + 16.0, plot.size.x, plot.size.y - 16.0)
	draw_rect(plot, Color("101b29"), true)

	var tr: Dictionary = pa["treadle_bounds_mm"]
	var cr: Dictionary = pa["crank_arm_bounds_mm"]
	var fg: Dictionary = pa["fixture_geometry"]
	var ty0 := float(tr["y_mm"][0])
	var ty1 := float(tr["y_mm"][1])
	var tz0 := float(tr["z_mm"][0])
	var tz1 := float(tr["z_mm"][1])
	var cheek_y := float(pa["birch_cheek_outer_y_mm"])
	var wall := float(fg["wall_thickness_mm"])
	var saddle_w := float(fg["saddle_width_mm"])
	var saddle_h := float(fg["saddle_height_mm"])
	var floor_z := float(fg["seat_floor_z_mm"])
	var pin_z: Array = pa["pin_bore_z_seated_mm"]

	var y_lo := ty0 - 20.0
	var y_hi := cheek_y + 22.0
	var z_lo := tz0 - 16.0
	var z_hi := maxf(float(pin_z[1]), tz0 - floor_z + saddle_h) + 8.0
	var xf := _plot_transform(geom_plot, y_lo, y_hi, z_lo, z_hi)

	# Birch cheek solid (Y = -311..-293)
	var ch0: Vector2 = _to_px(xf, cheek_y, z_hi - 3.0)
	var ch1: Vector2 = _to_px(xf, cheek_y + 18.0, z_lo + 3.0)
	var ch_rect := Rect2(ch0, ch1 - ch0).intersection(geom_plot)
	if ch_rect.has_area():
		draw_rect(ch_rect, Color(AMBER, 0.45), true)
		draw_rect(ch_rect, AMBER, false, 1.2)

	# Treadle
	var tp0: Vector2 = _to_px(xf, ty0, tz1)
	var tp1: Vector2 = _to_px(xf, ty1, tz0)
	draw_rect(Rect2(tp0, tp1 - tp0), SLAT, true)
	draw_rect(Rect2(tp0, tp1 - tp0), INK, false, 1.2)

	# Crank arm behind treadle (clears open -X throat & raised pin)
	var cp0: Vector2 = _to_px(xf, float(cr["y_mm"][0]), float(cr["z_mm"][1]))
	var cp1: Vector2 = _to_px(xf, float(cr["y_mm"][1]), float(cr["z_mm"][0]))
	draw_rect(Rect2(cp0, cp1 - cp0), Color(VIOLET, 0.65), true)
	draw_rect(Rect2(cp0, cp1 - cp0), VIOLET, false, 1.0)

	# Centered U-cradle (inboard face at ty_mid + saddle_w/2)
	var ty_mid := (ty0 + ty1) * 0.5
	var u_y0 := ty_mid - saddle_w * 0.5
	var u_y1 := ty_mid + saddle_w * 0.5
	var u_z0 := tz0 - floor_z
	var u_z1 := u_z0 + saddle_h
	for part_box in [
		[u_y0, u_y0 + wall, u_z0, u_z1],
		[u_y0, u_y1, u_z0, tz0],
		[u_y1 - wall, u_y1, u_z0, u_z1],
	]:
		var b0: Vector2 = _to_px(xf, part_box[0], part_box[3])
		var b1: Vector2 = _to_px(xf, part_box[1], part_box[2])
		var r := Rect2(b0, b1 - b0).intersection(geom_plot)
		if r.has_area():
			draw_rect(r, Color(TEAL if not blocked else BLUE, 0.45), true)
			draw_rect(r, TEAL if not blocked else BLUE, false, 1.2)

	# Highlight cheek overlap only if positive
	if u_y1 > cheek_y:
		var ov0: Vector2 = _to_px(xf, cheek_y, u_z1)
		var ov1: Vector2 = _to_px(xf, u_y1, u_z0)
		var ovr := Rect2(ov0, ov1 - ov0).intersection(geom_plot)
		if ovr.has_area():
			draw_rect(ovr, Color(HIT, 0.85), true)

	# Raised overhead locking pin dashed band
	var pin_y0: float = (_to_px(xf, 0.0, float(pin_z[1]))).y
	var pin_y1: float = (_to_px(xf, 0.0, float(pin_z[0]))).y
	var pin_hit := bool(pa.get("crank_arm_pin_overlap", false))
	draw_rect(Rect2(plot.position.x + 10, pin_y0, plot.size.x - 20, pin_y1 - pin_y0), Color(HIT if pin_hit else TEAL, 0.24), true)
	draw_dashed_line(Vector2(plot.position.x + 10, (pin_y0 + pin_y1) * 0.5),
		Vector2(plot.end.x - 10, (pin_y0 + pin_y1) * 0.5), HIT if pin_hit else GOLD, 1.2, 4.0)
	draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 6, plot.position.y + 12),
		"Amber: cheek · Violet: crank · Dashed: pin", HORIZONTAL_ALIGNMENT_LEFT, plot.size.x - 12, 9, MUTED)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	if blocked:
		_label(171, "Cheek gap %.1f mm vs %.0f mm wall → %.1f mm overlap" % [
			float(pa["treadle_to_cheek_gap_mm"]), wall, float(pa["min_cheek_overlap_mm"])
		], HIT, 10)
		_label(188, "Centered overlap %.1f mm · Crank conflict" % float(pa["centered_cheek_overlap_mm"]), GOLD, 10)
	else:
		var pin_clr := float(pin_z[0]) - float(cr["z_mm"][1])
		_label(171, "CLEAR FIT  ·  %.1f mm gap vs %.0f mm wall (0.0 mm overlap)" % [
			float(pa["treadle_to_cheek_gap_mm"]), wall
		], TEAL, 10)
		_label(188, "Open -X crank throat · Raised Ø%.0f pin clears +%.1f mm" % [float(fg.get("pin_diameter_mm", 10.0)), pin_clr], GOLD, 10)
	var tr_sz: Array = tr.get("size_mm", [0.0, 0.0, 0.0])
	_label(204, "3D treadle %.0f×%.0f×%.0f mm · Slim %.0f mm U-cradle" % [
		float(tr_sz[0]), float(tr_sz[1]), float(tr_sz[2]), saddle_w
	], MUTED, 9)


func _draw_plenum_shroud() -> void:
	var ps: Dictionary = fit_data.get("fixture_fits", {}).get("plenum_shroud", {})
	if ps.is_empty():
		return
	var status := str(ps.get("status", ""))
	var blocked := status.begins_with("blocked")
	var guard_hit := bool(ps.get("guard_intersects_plenum", false))
	var bulk_hit := bool(ps.get("bulkhead_obstructs_port", false))
	var overhang: Array = ps.get("flange_overhang_mm", [0.0, 0.0])
	var has_overhang := float(overhang[0]) > 0.0 or float(overhang[1]) > 0.0
	_label(17, "%s  ·  CTP-05 TRACER SHROUD (%s)" % [machine_id.to_upper(), str(ps.get("port_face", ""))],
		HIT if (blocked or has_overhang) else (AMBER if guard_hit or bulk_hit else TEAL), 11)

	var plot := Rect2(12, 26, size.x - 24, 126)
	var geom_plot := Rect2(plot.position.x, plot.position.y + 16.0, plot.size.x, plot.size.y - 16.0)
	draw_rect(plot, Color("101b29"), true)

	var face: Array = ps["plenum_face_mm"]
	var port_d := float(ps["port_diameter_mm"])
	var sh_fg: Dictionary = ps["fixture_geometry"]
	var sh_out_x := float(sh_fg["outer_x_mm"])
	var sh_out_y := float(sh_fg.get("outer_y_mm", sh_out_x))
	var sh_ap_x := float(sh_fg["aperture_x_mm"])
	var sh_ap_y := float(sh_fg.get("aperture_y_mm", sh_ap_x))
	var sh_out := maxf(sh_out_x, sh_out_y)
	var sh_ap := minf(sh_ap_x, sh_ap_y)
	var max_w := maxf(maxf(float(face[0]), sh_out_x) + 40.0, 1.0)
	var max_h := maxf(maxf(float(face[1]), sh_out_y) + 24.0, 1.0)
	var sc := minf(geom_plot.size.x / max_w, geom_plot.size.y / max_h)
	var c := geom_plot.get_center()

	# Plenum housing face
	var f_sz := Vector2(float(face[0]), float(face[1])) * sc
	var f_rect := Rect2(c - f_sz * 0.5, f_sz)
	draw_rect(f_rect, Color(SLAT, 0.55), true)
	draw_rect(f_rect, INK, false, 1.1)

	# Port circle
	var port_bad := port_d > sh_ap
	draw_circle(c, port_d * 0.5 * sc, Color(HIT if port_bad else BLUE, 0.45))
	draw_arc(c, port_d * 0.5 * sc, 0.0, TAU, 36, HIT if port_bad else BLUE, 1.6, true)

	# Shroud outer flange & clear inner aperture
	var out_r := Rect2(c - Vector2(sh_out_x, sh_out_y) * 0.5 * sc, Vector2(sh_out_x, sh_out_y) * sc)
	var ap_r := Rect2(c - Vector2(sh_ap_x, sh_ap_y) * 0.5 * sc, Vector2(sh_ap_x, sh_ap_y) * sc)
	draw_rect(out_r, Color(HIT if has_overhang else VIOLET, 0.22), true)
	draw_rect(out_r, HIT if has_overhang else VIOLET, false, 1.5)
	draw_rect(ap_r, HIT if port_bad else TEAL, false, 1.6)
	draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 6, plot.position.y + 12),
		"Blue: port · Teal: aperture · Violet: flange", HORIZONTAL_ALIGNMENT_LEFT, plot.size.x - 12, 9, MUTED)

	if guard_hit:
		var gy := c.y - 16.0 if machine_id != "d05" else c.y
		draw_rect(Rect2(plot.position.x + 8, gy - 3, plot.size.x - 16, 6), Color(HIT, 0.78), true)
		draw_string(ThemeDB.fallback_font, Vector2(plot.position.x + 10, gy - 6),
			"Rear splash guard slices plenum (%.0f mm)" % float(ps.get("guard_overlap_z_mm", 0.0)),
			HORIZONTAL_ALIGNMENT_LEFT, plot.size.x - 20, 9, HIT)

	draw_rect(plot, Color(0.24, 0.36, 0.48, 0.8), false, 1.0)
	if port_bad:
		_label(171, "BLOCKED  ·  Port Ø%.0f mm > %.0f mm aperture (%+.0f mm)" % [port_d, sh_ap, float(ps["aperture_margin_mm"])], HIT, 10)
		_label(188, "Port exceeds shroud inner aperture", GOLD, 10)
	elif has_overhang:
		_label(171, "OVERHANG  ·  Flange %.0f mm > face %.0f×%.0f mm" % [sh_out, float(face[0]), float(face[1])], HIT, 10)
		_label(188, "Overhang %.1f / %.1f mm on plenum face" % [float(overhang[0]), float(overhang[1])], GOLD, 10)
	elif bulk_hit or guard_hit:
		_label(171, "Port Ø%.0f mm clears aperture (%+.0f mm)" % [port_d, float(ps["aperture_margin_mm"])], TEAL, 10)
		_label(188, "Bulkhead or splash guard obstructs plenum", AMBER, 10)
	elif status == "clear_fit_with_louv1_unpinned":
		_label(171, "CLEAR FIT  ·  Port Ø%.0f mm clears %.0f mm (%+.0f mm)" % [port_d, sh_ap, float(ps["aperture_margin_mm"])], TEAL, 10)
		_label(188, "Zero flange overhang · Unpin LOUV1 hinges for seating", GOLD, 10)
	else:
		_label(171, "CLEAR FIT  ·  Port Ø%.0f mm clears %.0f mm (%+.0f mm)" % [port_d, sh_ap, float(ps["aperture_margin_mm"])], TEAL, 10)
		_label(188, "Face %.0f × %.0f mm · 0 mm overhang · 0 guard overlap" % [float(face[0]), float(face[1])], GOLD, 10)
	_label(204, "Shroud %.0f mm flange / %.0f mm aperture · unmeasured" % [sh_out, sh_ap], MUTED, 9)
