class_name HUDController
extends CanvasLayer
## Engineering overlay HUD for selecting concepts D01-D06, dog size, walk/potty/wash cycle,
## exploded/cutaway inspection, fault injection, and reading Home-Fit + live odor telemetry.

const CycleControllerScript := preload("res://scripts/cycle_controller.gd")

signal machine_selected(machine_id: String)
signal dog_size_selected(size_id: String)
signal phase_requested(phase_name: String)
signal auto_cycle_toggled(enabled: bool)
signal walk_speed_changed(speed_mps: float)
signal exploded_changed(amount: float)
signal cutaway_toggled(enabled: bool)
signal envelope_toggled(enabled: bool)
signal airflow_toggled(enabled: bool)
signal fault_toggled(fault_name: String, enabled: bool)
signal showroom_toggled(enabled: bool)
signal camera_reset_requested()

var _title_label: Label
var _tier_badge: Label
var _showroom_btn: Button
var _machine_buttons: Dictionary = {}
var _dog_buttons: Dictionary = {}
var _phase_buttons: Dictionary = {}
var _auto_btn: CheckButton
var _speed_slider: HSlider
var _speed_label: Label
var _explode_slider: HSlider
var _cutaway_btn: CheckButton
var _envelope_btn: CheckButton
var _airflow_btn: CheckButton
var _fault_checks: Dictionary = {}

var _fit_banner: Label
var _interlock_banner: Label
var _telemetry_label: Label
var _odor_bar: ProgressBar
var _scorecard_label: Label
var _summary_label: Label


func build_ui(machines: Array) -> void:
	var root := Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	# --- TOP BAR ---
	var top_bar := _make_panel(Color(0.07, 0.09, 0.13, 0.88))
	top_bar.anchor_left = 0.0
	top_bar.anchor_right = 1.0
	top_bar.offset_left = 12
	top_bar.offset_top = 10
	top_bar.offset_right = -12
	top_bar.offset_bottom = 58
	root.add_child(top_bar)

	var top_h := HBoxContainer.new()
	top_h.set_anchors_preset(Control.PRESET_FULL_RECT)
	top_h.add_theme_constant_override("separation", 12)
	top_bar.add_child(top_h)

	_title_label = Label.new()
	_title_label.text = "Dog Walk & Potty Machines"
	_title_label.add_theme_font_size_override("font_size", 18)
	_title_label.add_theme_color_override("font_color", Color(0.95, 0.97, 1.0))
	_title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top_h.add_child(_title_label)

	_tier_badge = Label.new()
	_tier_badge.text = " TIER A "
	_tier_badge.add_theme_font_size_override("font_size", 14)
	top_h.add_child(_tier_badge)

	var sim_badge := Label.new()
	sim_badge.text = "SIMULATION ONLY · NOT PHYSICALLY OR VETERINARY TESTED"
	sim_badge.add_theme_font_size_override("font_size", 12)
	sim_badge.add_theme_color_override("font_color", Color(0.98, 0.78, 0.34))
	top_h.add_child(sim_badge)

	_showroom_btn = Button.new()
	_showroom_btn.text = "Showroom (All 6)"
	_showroom_btn.toggle_mode = true
	_showroom_btn.toggled.connect(func(on: bool): showroom_toggled.emit(on))
	top_h.add_child(_showroom_btn)

	var reset_btn := Button.new()
	reset_btn.text = "Reset Cam"
	reset_btn.pressed.connect(func(): camera_reset_requested.emit())
	top_h.add_child(reset_btn)

	# --- LEFT CONTROLS PANEL ---
	var left_panel := _make_panel(Color(0.07, 0.09, 0.13, 0.86))
	left_panel.anchor_bottom = 1.0
	left_panel.offset_left = 12
	left_panel.offset_top = 66
	left_panel.offset_right = 312
	left_panel.offset_bottom = -12
	root.add_child(left_panel)

	var left_scroll := ScrollContainer.new()
	left_scroll.set_anchors_preset(Control.PRESET_FULL_RECT)
	left_panel.add_child(left_scroll)

	var left_v := VBoxContainer.new()
	left_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left_v.add_theme_constant_override("separation", 2)
	left_scroll.add_child(left_v)

	left_v.add_child(_section_hdr("1. Machine Concept (Keys 1–6)"))
	var m_grid := GridContainer.new()
	m_grid.columns = 3
	m_grid.add_theme_constant_override("h_separation", 4)
	m_grid.add_theme_constant_override("v_separation", 3)
	left_v.add_child(m_grid)
	for m in machines:
		var mid: String = str(m["machine_id"])
		var btn := Button.new()
		btn.text = str(m["code"])
		btn.tooltip_text = str(m["display_name"])
		btn.add_theme_font_size_override("font_size", 12)
		btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		btn.pressed.connect(func(): machine_selected.emit(mid))
		m_grid.add_child(btn)
		_machine_buttons[mid] = btn

	left_v.add_child(_section_hdr("2. Dog Size Envelope"))
	var d_box := HBoxContainer.new()
	d_box.add_theme_constant_override("separation", 4)
	left_v.add_child(d_box)
	for pair in [["small_8kg", "Small 8kg"], ["medium_22kg", "Med 22kg"], ["large_38kg", "Large 38kg"]]:
		var sid: String = pair[0]
		var dbtn := Button.new()
		dbtn.text = pair[1]
		dbtn.add_theme_font_size_override("font_size", 12)
		dbtn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		dbtn.pressed.connect(func(): dog_size_selected.emit(sid))
		d_box.add_child(dbtn)
		_dog_buttons[sid] = dbtn

	_fit_banner = Label.new()
	_fit_banner.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_fit_banner.add_theme_font_size_override("font_size", 11)
	left_v.add_child(_fit_banner)

	left_v.add_child(_section_hdr("3. Walk → Potty → Clean Cycle"))
	_auto_btn = CheckButton.new()
	_auto_btn.text = "Auto Cycle (Space)"
	_auto_btn.add_theme_font_size_override("font_size", 12)
	_auto_btn.toggled.connect(func(on: bool): auto_cycle_toggled.emit(on))
	left_v.add_child(_auto_btn)

	var p_grid := GridContainer.new()
	p_grid.columns = 2
	p_grid.add_theme_constant_override("h_separation", 4)
	p_grid.add_theme_constant_override("v_separation", 3)
	left_v.add_child(p_grid)
	for p_item in [
		["IDLE", "Idle"],
		["WALK", "Walk"],
		["POTTY_PAUSE", "Potty Pause"],
		["WASTE_CAPTURE", "Waste Capture"],
		["WASH_AND_DRY", "Wash & Dry"],
		["ODOR_PURGE", "Odor Purge"],
	]:
		var pname: String = p_item[0]
		var pbtn := Button.new()
		pbtn.text = p_item[1]
		pbtn.add_theme_font_size_override("font_size", 12)
		pbtn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		pbtn.pressed.connect(func(): phase_requested.emit(pname))
		p_grid.add_child(pbtn)
		_phase_buttons[pname] = pbtn

	_speed_label = Label.new()
	_speed_label.text = "Walk Pace: 1.1 m/s"
	_speed_label.add_theme_font_size_override("font_size", 11)
	left_v.add_child(_speed_label)
	_speed_slider = HSlider.new()
	_speed_slider.min_value = 0.3
	_speed_slider.max_value = 2.0
	_speed_slider.step = 0.1
	_speed_slider.value = 1.1
	_speed_slider.value_changed.connect(func(v: float):
		_speed_label.text = "Walk Pace: %.1f m/s" % v
		walk_speed_changed.emit(v)
	)
	left_v.add_child(_speed_slider)

	left_v.add_child(_section_hdr("4. CAD Inspection"))
	var exp_lbl := Label.new()
	exp_lbl.text = "Exploded View (Key E)"
	exp_lbl.add_theme_font_size_override("font_size", 11)
	left_v.add_child(exp_lbl)
	_explode_slider = HSlider.new()
	_explode_slider.min_value = 0.0
	_explode_slider.max_value = 1.0
	_explode_slider.step = 0.02
	_explode_slider.value = 0.0
	_explode_slider.value_changed.connect(func(v: float): exploded_changed.emit(v))
	left_v.add_child(_explode_slider)

	_cutaway_btn = CheckButton.new()
	_cutaway_btn.text = "X-Ray Frame Cutaway (X)"
	_cutaway_btn.add_theme_font_size_override("font_size", 12)
	_cutaway_btn.toggled.connect(func(on: bool): cutaway_toggled.emit(on))
	left_v.add_child(_cutaway_btn)

	_envelope_btn = CheckButton.new()
	_envelope_btn.text = "Dog Clearance Wireframe"
	_envelope_btn.add_theme_font_size_override("font_size", 12)
	_envelope_btn.button_pressed = true
	_envelope_btn.toggled.connect(func(on: bool): envelope_toggled.emit(on))
	left_v.add_child(_envelope_btn)

	_airflow_btn = CheckButton.new()
	_airflow_btn.text = "Airflow / Odor Plume"
	_airflow_btn.add_theme_font_size_override("font_size", 12)
	_airflow_btn.button_pressed = true
	_airflow_btn.toggled.connect(func(on: bool): airflow_toggled.emit(on))
	left_v.add_child(_airflow_btn)

	left_v.add_child(_section_hdr("5. Safety Fault Injection"))
	for f_item in [
		["occupancy_override", "Occupancy Override (Block Wash)"],
		["paw_guard_tripped", "Paw / Tail Guard Trip"],
		["power_loss", "Power Loss (Safe Brake)"],
		["odor_fan_off", "Odor Fan Off (Leak Test)"],
	]:
		var fkey: String = f_item[0]
		var cb := CheckBox.new()
		cb.text = f_item[1]
		cb.add_theme_font_size_override("font_size", 11)
		cb.toggled.connect(func(on: bool): fault_toggled.emit(fkey, on))
		left_v.add_child(cb)
		_fault_checks[fkey] = cb

	# --- RIGHT TELEMETRY & HOME-FIT PANEL ---
	var right_panel := _make_panel(Color(0.07, 0.09, 0.13, 0.86))
	right_panel.anchor_left = 1.0
	right_panel.anchor_right = 1.0
	right_panel.anchor_bottom = 1.0
	right_panel.offset_left = -326
	right_panel.offset_top = 66
	right_panel.offset_right = -12
	right_panel.offset_bottom = -12
	root.add_child(right_panel)

	var right_v := VBoxContainer.new()
	right_v.set_anchors_preset(Control.PRESET_FULL_RECT)
	right_v.add_theme_constant_override("separation", 6)
	right_panel.add_child(right_v)

	right_v.add_child(_section_hdr("Live Cycle & Odor Telemetry"))
	_interlock_banner = Label.new()
	_interlock_banner.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_interlock_banner.add_theme_font_size_override("font_size", 12)
	right_v.add_child(_interlock_banner)

	_telemetry_label = Label.new()
	_telemetry_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_telemetry_label.add_theme_font_size_override("font_size", 13)
	_telemetry_label.add_theme_color_override("font_color", Color(0.88, 0.93, 0.98))
	right_v.add_child(_telemetry_label)

	var odor_lbl := Label.new()
	odor_lbl.text = "Simulated Room Odor Index (0–40 ppm, unmeasured)"
	odor_lbl.add_theme_font_size_override("font_size", 11)
	odor_lbl.add_theme_color_override("font_color", Color(0.72, 0.80, 0.88))
	right_v.add_child(odor_lbl)

	_odor_bar = ProgressBar.new()
	_odor_bar.min_value = 0.0
	_odor_bar.max_value = 40.0
	_odor_bar.value = 1.2
	_odor_bar.custom_minimum_size = Vector2(0, 18)
	right_v.add_child(_odor_bar)

	right_v.add_child(_section_hdr("Home-Fit & Odor Scorecard"))
	_scorecard_label = Label.new()
	_scorecard_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_scorecard_label.add_theme_font_size_override("font_size", 12)
	_scorecard_label.add_theme_color_override("font_color", Color(0.84, 0.90, 0.95))
	right_v.add_child(_scorecard_label)

	right_v.add_child(_section_hdr("Architecture Summary"))
	_summary_label = Label.new()
	_summary_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_summary_label.add_theme_font_size_override("font_size", 11)
	_summary_label.add_theme_color_override("font_color", Color(0.75, 0.82, 0.88))
	right_v.add_child(_summary_label)


func _make_panel(bg: Color) -> PanelContainer:
	var pc := PanelContainer.new()
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = Color(0.24, 0.34, 0.44, 0.75)
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(8)
	sb.content_margin_left = 10
	sb.content_margin_right = 10
	sb.content_margin_top = 8
	sb.content_margin_bottom = 8
	pc.add_theme_stylebox_override("panel", sb)
	return pc


func _section_hdr(txt: String) -> Label:
	var lbl := Label.new()
	lbl.text = txt
	lbl.add_theme_font_size_override("font_size", 12)
	lbl.add_theme_color_override("font_color", Color(0.45, 0.82, 0.98))
	return lbl


func sync_controls(
	machine_id: String,
	dog_size_id: String,
	showroom: bool,
	exploded_val: float,
	cutaway_val: bool,
	auto_val: bool = false,
	max_speed_mps: float = 1.6,
	target_speed_mps: float = 1.1,
	faults: Dictionary = {},
) -> void:
	_showroom_btn.set_pressed_no_signal(showroom)
	_explode_slider.set_value_no_signal(exploded_val)
	_cutaway_btn.set_pressed_no_signal(cutaway_val)
	_auto_btn.set_pressed_no_signal(auto_val)
	_speed_slider.max_value = max_speed_mps
	_speed_slider.set_value_no_signal(clampf(target_speed_mps, _speed_slider.min_value, max_speed_mps))
	_speed_label.text = "Walk Pace: %.1f / %.1f m/s" % [_speed_slider.value, max_speed_mps]
	for fkey in _fault_checks.keys():
		if faults.has(fkey):
			(_fault_checks[fkey] as CheckBox).set_pressed_no_signal(bool(faults[fkey]))
	for mid in _machine_buttons.keys():
		(_machine_buttons[mid] as Button).disabled = (mid == machine_id and not showroom)
	for sid in _dog_buttons.keys():
		(_dog_buttons[sid] as Button).disabled = (sid == dog_size_id)


func update_state(
	machine_data: Dictionary,
	fit_info: Dictionary,
	ctrl: CycleControllerScript,
	showroom: bool,
) -> void:
	var code: String = str(machine_data.get("code", "D01"))
	var tier: String = str(machine_data.get("home_fit_tier", "Tier A"))
	_title_label.text = (
		"Showroom — All 6 OpenSCAD Concepts (Active: %s)" % code
		if showroom
		else str(machine_data.get("display_name", code))
	)
	_tier_badge.text = " %s " % tier
	if tier == "Tier A":
		_tier_badge.add_theme_color_override("font_color", Color(0.32, 0.92, 0.56))
	elif tier == "Tier B":
		_tier_badge.add_theme_color_override("font_color", Color(0.98, 0.72, 0.24))
	else:
		_tier_badge.add_theme_color_override("font_color", Color(0.98, 0.36, 0.36))

	var fits: bool = bool(fit_info.get("fits", true))
	if fits:
		_fit_banner.text = "Envelope Fit: PASS (deck, splash height & weight clear)"
		_fit_banner.add_theme_color_override("font_color", Color(0.34, 0.92, 0.56))
	else:
		var deficits: Array[String] = []
		var l_ov: float = float(fit_info.get("length_overflow_mm", 0.0))
		var w_ov: float = float(fit_info.get("width_overflow_mm", 0.0))
		var s_def: float = float(fit_info.get("splash_height_deficit_mm", 0.0))
		var h_def: float = float(fit_info.get("headroom_deficit_mm", 0.0))
		var m_ov: float = float(fit_info.get("weight_overflow_kg", 0.0))
		if l_ov > 0.0:
			deficits.append("+%.0f mm len" % l_ov)
		if w_ov > 0.0:
			deficits.append("+%.0f mm wid" % w_ov)
		if s_def > 0.0:
			deficits.append("+%.0f mm splash" % s_def)
		if h_def > 0.0:
			deficits.append("+%.0f mm headroom" % h_def)
		if m_ov > 0.0:
			deficits.append("+%.0f kg mass" % m_ov)
		_fit_banner.text = "OUT OF ENVELOPE: " + ", ".join(deficits)
		_fit_banner.add_theme_color_override("font_color", Color(0.98, 0.30, 0.30))

	if ctrl.interlock_blocked:
		_interlock_banner.text = "SAFETY HALT: " + ctrl.interlock_reason
		_interlock_banner.add_theme_color_override("font_color", Color(0.99, 0.32, 0.32))
	elif not ctrl.passive_notice.is_empty():
		_interlock_banner.text = ctrl.passive_notice
		_interlock_banner.add_theme_color_override("font_color", Color(0.45, 0.85, 0.98))
	else:
		_interlock_banner.text = "Interlocks: NOMINAL (hardware ratings unmeasured)"
		_interlock_banner.add_theme_color_override("font_color", Color(0.38, 0.90, 0.58))

	_telemetry_label.text = (
		"Phase: %s%s\n"
		+ "Dog Sensor: %s | Belt: %.2f m/s\n"
		+ "Waste Gate: %s | Wash/Dry: %s\n"
		+ "Carbon Fan: %.0f CFM | Odor: %.1f ppm"
	) % [
		ctrl.phase,
		" (AUTO)" if ctrl.auto_cycle else "",
		"PRESENT" if ctrl.dog_present else "CLEAR",
		ctrl.belt_speed_mps,
		"OPEN/DUMP" if ctrl.gate_open else "SEALED",
		"ACTIVE" if ctrl.wash_active else "OFF",
		ctrl.fan_cfm_active,
		ctrl.odor_index_ppm,
	]
	_odor_bar.value = ctrl.odor_index_ppm

	var fp: Array = machine_data.get("deployed_footprint_mm", [0, 0, 0])
	var flags: Array = machine_data.get("tier_flags", [])
	var flag_txt: String = "None" if flags.is_empty() else ", ".join(flags)
	_scorecard_label.text = (
		"Doorway: %s (%.0f mm min)\n"
		+ "Footprint: %.0f × %.0f × %.0f mm (%.2f m²)\n"
		+ "Mass: %.1f kg | Overhead Moving: %.2f kg\n"
		+ "Noise Est: %.0f dBA | Power: %s\n"
		+ "Odor Tier: %s (%.1f kg carbon)\n"
		+ "Dogs: %s\n"
		+ "Flags: %s"
	) % [
		"PASS" if bool(machine_data.get("doorway_pass", false)) else "FAIL",
		float(machine_data.get("doorway_min_mm", 0.0)),
		float(fp[0]),
		float(fp[1]),
		float(fp[2]),
		float(machine_data.get("deployed_area_m2", 0.0)),
		float(machine_data.get("estimated_mass_kg", 0.0)),
		float(machine_data.get("overhead_moving_mass_kg", 0.0)),
		float(machine_data.get("estimated_noise_dba", 0.0)),
		str(machine_data.get("power_class", "")),
		str(machine_data.get("odor_control_tier", "")).to_upper(),
		float(machine_data.get("carbon_bed_mass_kg", 0.0)),
		", ".join(machine_data.get("supported_dog_sizes", [])),
		flag_txt,
	]
	_summary_label.text = str(machine_data.get("summary", ""))
