class_name HUDController
extends CanvasLayer
## Engineering overlay HUD for selecting concepts D01-D06, dog size, walk/potty/wash cycle,
## exploded/cutaway inspection, safety fault injection, CTP-01..06 Test-Rig mode,
## clickable 3D subassembly Sub-BOM/STO inspector, and live odor/power sparkline graphs.

const GuardCheck := preload("res://scripts/guard_check.gd")
const GaugeApproach := preload("res://scripts/gauge_approach.gd")
const OpeningMap := preload("res://scripts/opening_map.gd")
const OpeningDetail := preload("res://scripts/opening_detail.gd")
const PadCoverage := preload("res://scripts/pad_coverage.gd")
const ZoneFitDiagramScript := preload("res://scripts/zone_fit_diagram.gd")
const CradleProfileScript := preload("res://scripts/cradle_profile.gd")
const CycleControllerScript := preload("res://scripts/cycle_controller.gd")
const TelemetryGraphScript := preload("res://scripts/telemetry_graph.gd")
const HILConsolePanelScript := preload("res://scripts/hil_console_panel.gd")

const FIXTURE_FIT_KEYS := {
	"sto_drop_timer_mount": "timer_clamp",
	"pedal_abuse_load_adapter": "pedal_adapter",
	"smoke_tracer_plenum_shroud": "plenum_shroud",
}
const FIXTURE_FIT_LABELS := {
	"sto_drop_timer_mount": "Timer clamp",
	"pedal_abuse_load_adapter": "Pedal adapter",
	"smoke_tracer_plenum_shroud": "Plenum shroud",
}

signal machine_selected(machine_id: String)
signal dog_size_selected(size_id: String)
signal phase_requested(phase_name: String)
signal auto_cycle_toggled(enabled: bool)
signal walk_speed_changed(speed_mps: float)
signal exploded_changed(amount: float)
signal cutaway_toggled(enabled: bool)
signal fold_deck_toggled(enabled: bool)
signal envelope_toggled(enabled: bool)
signal airflow_toggled(enabled: bool)
signal fault_toggled(fault_name: String, enabled: bool)
signal reset_pressed
signal showroom_toggled(enabled: bool)
signal gauge_mode_selected(mode: String)
signal gauge_progress_changed(progress: int)
signal opening_selected(kind: String, index: int, blade_index: int)
signal rig_travel_changed(step: int)
signal rig_pose_selected(pose: String)
signal rig_protocol_selected(index: int)
signal rig_fixture_selected(part: String)
signal rig_zone_selected(mode: String)
signal test_rig_toggled(enabled: bool)
signal test_rig_layout_selected(layout_mode: String)
signal build_guide_toggled(enabled: bool)
signal build_guide_stepped(delta: int)
signal build_guide_machine_selected(machine_id: String)
signal print_kit_toggled(enabled: bool)
signal hil_console_toggled(enabled: bool)
signal hil_scenario_selected(scenario_idx: int)
signal hil_scenario_stepped(delta: int)
signal hil_play_toggled(playing: bool)
signal hil_progress_changed(progress: float)
signal inspector_cleared()
signal camera_reset_requested()

var _title_label: Label
var _tier_badge: Label
var _showroom_btn: Button
var _test_rig_btn: Button
var _build_guide_btn: Button
var _print_kit_btn: Button
var _hil_btn: Button
var _rig_layout_box: VBoxContainer
var _rig_overlay_box: VBoxContainer
var _rig_profile: CradleProfileScript
var _rig_note: Label
var _rig_blocked := false
var _cradle_controls: VBoxContainer
var _opening_controls: VBoxContainer
var _opening_map: OpeningMap
var _opening_detail: OpeningDetail
var _gauge_modes: HBoxContainer
var _gauge_buttons: Dictionary = {}
var _slot_modes: HBoxContainer
var _depth_button: Button
var _guard_button: Button
var _zone_modes: HBoxContainer
var _apron_end_row: HBoxContainer
var _rig_zone_buttons: Dictionary = {}
var _zone_diagram: ZoneFitDiagramScript
var _guard_controls: HBoxContainer
var _guard_diagram: GuardCheck
var _flip_button: Button
var _find_overlap: Button
var _depth_jumps: HBoxContainer
var _surface_buttons: Dictionary = {}
var _gauge_box: VBoxContainer
var _gauge_diagram: GaugeApproach
var _gauge_slider: HSlider
var _gauge_caption: Label
var _opening_kinds: Dictionary = {}
var _blade_buttons: Array[Button] = []
var _rig_travel: HSlider
var _rig_travel_label: Label
var _pad_coverage: PadCoverage
var _rig_pose_buttons: Dictionary = {}
var _rig_protocol_buttons: Array[Button] = []
var _rig_fixture_buttons: Dictionary = {}
var _rig_layout_buttons: Dictionary = {}
var _build_guide_box: VBoxContainer
var _bg_stage_label: Label
var _bg_prev_btn: Button
var _bg_next_btn: Button
var _bg_machine_buttons: Dictionary = {}
var _live_controls: VBoxContainer
var _hil_machine_buttons: Dictionary = {}
var _hil_cases_hdr: Label
var _hil_cases_scroll: ScrollContainer
var _hil_case_buttons: Array[Button] = []
var _hil_machine_ids: Array[String] = []
var _hil_events: Array[VBoxContainer] = []
var _hil_event_buttons: Array = []
var _hil_visible_index := -1
var _hil_last_idx := 0
var _hil_last_total := 1
var _hil_controls_box: VBoxContainer
var _hil_selector: OptionButton
var _hil_prev_btn: Button
var _hil_play_btn: Button
var _hil_next_btn: Button
var _hil_scrubber: HSlider
var _hil_scrub_label: Label
var _hil_panel_box: VBoxContainer
var _hil_panel: HILConsolePanelScript
var _telemetry_box: VBoxContainer
var _machine_details_box: VBoxContainer

var _machine_buttons: Dictionary = {}
var _dog_buttons: Dictionary = {}
var _phase_buttons: Dictionary = {}
var _auto_btn: CheckButton
var _speed_slider: HSlider
var _speed_label: Label
var _explode_slider: HSlider
var _cutaway_btn: CheckButton
var _fold_deck_btn: CheckButton
var _envelope_btn: CheckButton
var _airflow_btn: CheckButton
var _fault_checks: Dictionary = {}
var _reset_btn: Button

var _fit_banner: Label
var _interlock_banner: Label
var _telemetry_label: Label
var _odor_bar: ProgressBar
var _telemetry_graph: TelemetryGraphScript
var _inspector_title: Label
var _inspector_body: Label
var _inspector_clear_btn: Button
var _scorecard_label: Label
var _summary_label: Label


func build_ui(machines: Array, hil_scenarios: Array, rig_data: Dictionary) -> void:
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
	top_h.add_theme_constant_override("separation", 6)
	top_bar.add_child(top_h)

	_title_label = Label.new()
	_title_label.text = "Dog Walk & Potty Machines"
	_title_label.add_theme_font_size_override("font_size", 14)
	_title_label.add_theme_color_override("font_color", Color(0.95, 0.97, 1.0))
	_title_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top_h.add_child(_title_label)

	_tier_badge = Label.new()
	_tier_badge.text = " TIER A "
	_tier_badge.add_theme_font_size_override("font_size", 12)
	top_h.add_child(_tier_badge)

	var sim_badge := Label.new()
	sim_badge.text = "SIM ONLY · UNMEASURED"
	sim_badge.add_theme_font_size_override("font_size", 10)
	sim_badge.add_theme_color_override("font_color", Color(0.98, 0.78, 0.34))
	top_h.add_child(sim_badge)

	_hil_btn = Button.new()
	_hil_btn.text = "HIL (H)"
	_hil_btn.toggle_mode = true
	_hil_btn.add_theme_font_size_override("font_size", 11)
	_hil_btn.toggled.connect(func(on: bool): hil_console_toggled.emit(on))
	top_h.add_child(_hil_btn)

	_build_guide_btn = Button.new()
	_build_guide_btn.text = "Build (B)"
	_build_guide_btn.toggle_mode = true
	_build_guide_btn.add_theme_font_size_override("font_size", 11)
	_build_guide_btn.toggled.connect(func(on: bool): build_guide_toggled.emit(on))
	top_h.add_child(_build_guide_btn)

	_print_kit_btn = Button.new()
	_print_kit_btn.text = "Print (P)"
	_print_kit_btn.toggle_mode = true
	_print_kit_btn.add_theme_font_size_override("font_size", 11)
	_print_kit_btn.toggled.connect(func(on: bool): print_kit_toggled.emit(on))
	top_h.add_child(_print_kit_btn)

	_test_rig_btn = Button.new()
	_test_rig_btn.text = "Test Rig (T)"
	_test_rig_btn.toggle_mode = true
	_test_rig_btn.add_theme_font_size_override("font_size", 11)
	_test_rig_btn.toggled.connect(func(on: bool): test_rig_toggled.emit(on))
	top_h.add_child(_test_rig_btn)

	_showroom_btn = Button.new()
	_showroom_btn.text = "Showroom (Tab)"
	_showroom_btn.toggle_mode = true
	_showroom_btn.add_theme_font_size_override("font_size", 11)
	_showroom_btn.toggled.connect(func(on: bool): showroom_toggled.emit(on))
	top_h.add_child(_showroom_btn)

	var reset_btn := Button.new()
	reset_btn.text = "Reset Cam"
	reset_btn.add_theme_font_size_override("font_size", 11)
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
	left_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	left_panel.add_child(left_scroll)

	var left_pad := MarginContainer.new()
	left_pad.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left_pad.add_theme_constant_override("margin_right", 8)
	left_scroll.add_child(left_pad)

	var left_v := VBoxContainer.new()
	left_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left_v.add_theme_constant_override("separation", 2)
	left_pad.add_child(left_v)

	_build_rig_picker(left_v, rig_data)

	# Interactive Safety HIL Console box (shown only in HIL Console mode)
	_hil_controls_box = VBoxContainer.new()
	_hil_controls_box.add_theme_constant_override("separation", 3)
	_hil_controls_box.visible = false
	left_v.add_child(_hil_controls_box)
	_hil_controls_box.add_child(_section_hdr("Safety HIL Console (Keys [ / ] · Space)"))
	_hil_selector = OptionButton.new()
	_hil_selector.add_theme_font_size_override("font_size", 11)
	_hil_selector.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hil_selector.fit_to_longest_item = false
	_hil_selector.clip_text = true
	_hil_selector.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	for i in range(hil_scenarios.size()):
		var sc: Dictionary = hil_scenarios[i]
		var lbl := "%s [%s] %s" % [
			str(sc.get("scenario_id", "HIL")),
			str(sc.get("machine_id", "")).to_upper(),
			str(sc.get("short_title", "")),
		]
		_hil_selector.add_item(lbl, i)
	_hil_selector.item_selected.connect(func(idx: int): hil_scenario_selected.emit(idx))
	_hil_controls_box.add_child(_hil_selector)

	var hil_nav_row := HBoxContainer.new()
	hil_nav_row.add_theme_constant_override("separation", 4)
	_hil_controls_box.add_child(hil_nav_row)
	_hil_prev_btn = Button.new()
	_hil_prev_btn.text = "Prev ([)"
	_hil_prev_btn.add_theme_font_size_override("font_size", 11)
	_hil_prev_btn.pressed.connect(func(): hil_scenario_stepped.emit(-1))
	hil_nav_row.add_child(_hil_prev_btn)
	_hil_play_btn = Button.new()
	_hil_play_btn.text = "Play (Space)"
	_hil_play_btn.toggle_mode = true
	_hil_play_btn.add_theme_font_size_override("font_size", 11)
	_hil_play_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hil_play_btn.toggled.connect(func(on: bool): hil_play_toggled.emit(on))
	hil_nav_row.add_child(_hil_play_btn)
	_hil_next_btn = Button.new()
	_hil_next_btn.text = "Next (])"
	_hil_next_btn.add_theme_font_size_override("font_size", 11)
	_hil_next_btn.pressed.connect(func(): hil_scenario_stepped.emit(1))
	hil_nav_row.add_child(_hil_next_btn)

	_hil_scrub_label = Label.new()
	_hil_scrub_label.text = "Waveform Cursor: 65%"
	_hil_scrub_label.add_theme_font_size_override("font_size", 11)
	_hil_controls_box.add_child(_hil_scrub_label)
	_hil_scrubber = HSlider.new()
	_hil_scrubber.min_value = 0.0
	_hil_scrubber.max_value = 1.0
	_hil_scrubber.step = 0.005
	_hil_scrubber.value = 0.65
	_hil_scrubber.value_changed.connect(func(v: float): hil_progress_changed.emit(v))
	_hil_controls_box.add_child(_hil_scrubber)
	_build_hil_picker(machines, hil_scenarios)

	# Interactive Build Guide stepper bar (shown only in Build Guide mode)
	_build_guide_box = VBoxContainer.new()
	_build_guide_box.add_theme_constant_override("separation", 3)
	_build_guide_box.visible = false
	left_v.add_child(_build_guide_box)
	_build_guide_box.add_child(_section_hdr("Build Guide Stepper (Keys [ / ])"))
	var bg_m_row := GridContainer.new()
	bg_m_row.columns = 3
	bg_m_row.add_theme_constant_override("h_separation", 4)
	bg_m_row.add_theme_constant_override("v_separation", 3)
	_build_guide_box.add_child(bg_m_row)
	for m in machines:
		var bmid: String = str(m["machine_id"])
		var bg_m: Dictionary = m.get("build_guide", {})
		var scnt: int = int(bg_m.get("stage_count", 0))
		if scnt <= 0:
			continue
		var bmbtn := _picker_button("%s (%d)" % [str(m["code"]), scnt])
		bmbtn.tooltip_text = str(m["display_name"])
		bmbtn.add_theme_font_size_override("font_size", 11)
		bmbtn.pressed.connect(func(): build_guide_machine_selected.emit(bmid))
		bg_m_row.add_child(bmbtn)
		_bg_machine_buttons[bmid] = bmbtn
	var bg_step_row := HBoxContainer.new()
	bg_step_row.add_theme_constant_override("separation", 4)
	_build_guide_box.add_child(bg_step_row)
	_bg_prev_btn = Button.new()
	_bg_prev_btn.text = "Prev ([)"
	_bg_prev_btn.add_theme_font_size_override("font_size", 11)
	_bg_prev_btn.pressed.connect(func(): build_guide_stepped.emit(-1))
	bg_step_row.add_child(_bg_prev_btn)
	_bg_stage_label = Label.new()
	_bg_stage_label.text = "Stage 1 / 8"
	_bg_stage_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_bg_stage_label.add_theme_font_size_override("font_size", 12)
	_bg_stage_label.add_theme_color_override("font_color", Color(0.98, 0.88, 0.34))
	_bg_stage_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bg_step_row.add_child(_bg_stage_label)
	_bg_next_btn = Button.new()
	_bg_next_btn.text = "Next (])"
	_bg_next_btn.add_theme_font_size_override("font_size", 11)
	_bg_next_btn.pressed.connect(func(): build_guide_stepped.emit(1))
	bg_step_row.add_child(_bg_next_btn)

	_live_controls = VBoxContainer.new()
	_live_controls.add_theme_constant_override("separation", 2)
	left_v.add_child(_live_controls)
	_live_controls.add_child(_section_hdr("1. Machine Concept (Keys 1–6)"))
	var m_grid := GridContainer.new()
	m_grid.columns = 3
	m_grid.add_theme_constant_override("h_separation", 4)
	m_grid.add_theme_constant_override("v_separation", 3)
	_live_controls.add_child(m_grid)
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

	_live_controls.add_child(_section_hdr("2. Dog Size Envelope"))
	var d_box := HBoxContainer.new()
	d_box.add_theme_constant_override("separation", 4)
	_live_controls.add_child(d_box)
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
	_live_controls.add_child(_fit_banner)

	_live_controls.add_child(_section_hdr("3. Walk → Potty → Clean Cycle"))
	_auto_btn = CheckButton.new()
	_auto_btn.text = "Auto Cycle (Space)"
	_auto_btn.add_theme_font_size_override("font_size", 12)
	_auto_btn.toggled.connect(func(on: bool): auto_cycle_toggled.emit(on))
	_live_controls.add_child(_auto_btn)

	var p_grid := GridContainer.new()
	p_grid.columns = 2
	p_grid.add_theme_constant_override("h_separation", 4)
	p_grid.add_theme_constant_override("v_separation", 3)
	_live_controls.add_child(p_grid)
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
	_live_controls.add_child(_speed_label)
	_speed_slider = HSlider.new()
	_speed_slider.min_value = 0.3
	_speed_slider.max_value = 2.0
	_speed_slider.step = 0.1
	_speed_slider.value = 1.1
	_speed_slider.value_changed.connect(func(v: float):
		_speed_label.text = "Walk Pace: %.1f m/s" % v
		walk_speed_changed.emit(v)
	)
	_live_controls.add_child(_speed_slider)

	_live_controls.add_child(_section_hdr("4. CAD Inspection (Click Part)"))
	var exp_lbl := Label.new()
	exp_lbl.text = "Exploded View (Key E)"
	exp_lbl.add_theme_font_size_override("font_size", 11)
	_live_controls.add_child(exp_lbl)
	_explode_slider = HSlider.new()
	_explode_slider.min_value = 0.0
	_explode_slider.max_value = 1.0
	_explode_slider.step = 0.02
	_explode_slider.value = 0.0
	_explode_slider.value_changed.connect(func(v: float): exploded_changed.emit(v))
	_live_controls.add_child(_explode_slider)

	_cutaway_btn = CheckButton.new()
	_cutaway_btn.text = "X-Ray Frame Cutaway (X)"
	_cutaway_btn.add_theme_font_size_override("font_size", 12)
	_cutaway_btn.toggled.connect(func(on: bool): cutaway_toggled.emit(on))
	_live_controls.add_child(_cutaway_btn)

	_fold_deck_btn = CheckButton.new()
	_fold_deck_btn.text = "Fold / Stow Deck (F · D03)"
	_fold_deck_btn.add_theme_font_size_override("font_size", 12)
	_fold_deck_btn.toggled.connect(func(on: bool): fold_deck_toggled.emit(on))
	_live_controls.add_child(_fold_deck_btn)

	_envelope_btn = CheckButton.new()
	_envelope_btn.text = "Dog Clearance Wireframe"
	_envelope_btn.add_theme_font_size_override("font_size", 12)
	_envelope_btn.button_pressed = true
	_envelope_btn.toggled.connect(func(on: bool): envelope_toggled.emit(on))
	_live_controls.add_child(_envelope_btn)

	_airflow_btn = CheckButton.new()
	_airflow_btn.text = "Airflow, Spray & Odor Plume"
	_airflow_btn.add_theme_font_size_override("font_size", 12)
	_airflow_btn.button_pressed = true
	_airflow_btn.toggled.connect(func(on: bool): airflow_toggled.emit(on))
	_live_controls.add_child(_airflow_btn)

	_live_controls.add_child(_section_hdr("5. Safety Fault Injection"))
	for f_item in [
		["occupancy_override", "Occupancy Override (Block Wash)"],
		["paw_guard_tripped", "Paw / Tail Guard Trip"],
		["walk_key_out", "Walk Key Pulled (D02 & D06)"],
		["power_loss", "Power Loss (Safe Brake)"],
		["odor_fan_off", "Odor Fan Off (Leak Test)"],
	]:
		var fkey: String = f_item[0]
		var cb := CheckBox.new()
		cb.text = f_item[1]
		cb.add_theme_font_size_override("font_size", 11)
		cb.toggled.connect(func(on: bool): fault_toggled.emit(fkey, on))
		_live_controls.add_child(cb)
		_fault_checks[fkey] = cb

	# --- RIGHT TELEMETRY, SPARKLINES & SUBASSEMBLY INSPECTOR PANEL ---
	var right_panel := _make_panel(Color(0.07, 0.09, 0.13, 0.86))
	right_panel.anchor_left = 1.0
	right_panel.anchor_right = 1.0
	right_panel.anchor_bottom = 1.0
	right_panel.offset_left = -336
	right_panel.offset_top = 66
	right_panel.offset_right = -12
	right_panel.offset_bottom = -12
	root.add_child(right_panel)

	var right_scroll := ScrollContainer.new()
	right_scroll.set_anchors_preset(Control.PRESET_FULL_RECT)
	right_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	right_panel.add_child(right_scroll)

	# Minor #2: right inner margin prevents vertical scrollbar overlap on long scrolled cards
	var right_margin := MarginContainer.new()
	right_margin.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right_margin.add_theme_constant_override("margin_right", 8)
	right_scroll.add_child(right_margin)

	var right_v := VBoxContainer.new()
	right_v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right_v.add_theme_constant_override("separation", 5)
	right_margin.add_child(right_v)

	_interlock_banner = Label.new()
	_interlock_banner.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_interlock_banner.add_theme_font_size_override("font_size", 12)
	right_v.add_child(_interlock_banner)
	# Shown only while a relay waits for RST1, next to the banner that asks for it.
	_reset_btn = Button.new()
	_reset_btn.text = "Reset (S)"
	_reset_btn.visible = false
	_reset_btn.add_theme_font_size_override("font_size", 12)
	_reset_btn.pressed.connect(func(): reset_pressed.emit())
	right_v.add_child(_reset_btn)

	_rig_profile = CradleProfileScript.new()
	_rig_profile.visible = false
	right_v.add_child(_rig_profile)
	_build_gauge_controls(right_v)
	_opening_detail = OpeningDetail.new()
	_opening_detail.visible = false
	right_v.add_child(_opening_detail)
	_zone_diagram = ZoneFitDiagramScript.new()
	_zone_diagram.visible = false
	right_v.add_child(_zone_diagram)
	_rig_note = _section_hdr("")
	_rig_note.visible = false
	_rig_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right_v.add_child(_rig_note)

	# Wave 9A: Live Safety HIL Waveform Oscilloscope container (visible only in HIL Console mode)
	_hil_panel_box = VBoxContainer.new()
	_hil_panel_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hil_panel_box.add_theme_constant_override("separation", 4)
	_hil_panel_box.visible = false
	right_v.add_child(_hil_panel_box)
	_hil_panel_box.add_child(_section_hdr("1 ms Safety HIL Oscilloscope"))
	_hil_panel = HILConsolePanelScript.new()
	_hil_panel_box.add_child(_hil_panel)

	_telemetry_box = VBoxContainer.new()
	_telemetry_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_telemetry_box.add_theme_constant_override("separation", 4)
	right_v.add_child(_telemetry_box)

	_telemetry_box.add_child(_section_hdr("Live Cycle, Power & Odor Telemetry"))
	_telemetry_label = Label.new()
	_telemetry_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_telemetry_label.add_theme_font_size_override("font_size", 12)
	_telemetry_label.add_theme_color_override("font_color", Color(0.88, 0.93, 0.98))
	_telemetry_box.add_child(_telemetry_label)

	_odor_bar = ProgressBar.new()
	_odor_bar.min_value = 0.0
	_odor_bar.max_value = 40.0
	_odor_bar.value = 1.2
	_odor_bar.custom_minimum_size = Vector2(0, 16)
	_telemetry_box.add_child(_odor_bar)

	_telemetry_graph = TelemetryGraphScript.new()
	_telemetry_box.add_child(_telemetry_graph)

	# Subassembly / CTP Fixture Inspector Card
	var insp_hdr_row := HBoxContainer.new()
	insp_hdr_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right_v.add_child(insp_hdr_row)
	_inspector_title = _section_hdr("Subassembly BOM & STO Inspector")
	_inspector_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_inspector_title.custom_minimum_size = Vector2(140, 0)
	_inspector_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	insp_hdr_row.add_child(_inspector_title)

	_inspector_clear_btn = Button.new()
	_inspector_clear_btn.text = "Clear"
	_inspector_clear_btn.add_theme_font_size_override("font_size", 10)
	_inspector_clear_btn.visible = false
	_inspector_clear_btn.pressed.connect(func(): inspector_cleared.emit())
	insp_hdr_row.add_child(_inspector_clear_btn)

	var insp_box := _make_panel(Color(0.09, 0.13, 0.19, 0.92))
	insp_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right_v.add_child(insp_box)
	_inspector_body = Label.new()
	_inspector_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_inspector_body.custom_minimum_size = Vector2(180, 0)
	_inspector_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_inspector_body.add_theme_font_size_override("font_size", 11)
	_inspector_body.add_theme_color_override("font_color", Color(0.82, 0.92, 0.98))
	_inspector_body.text = "Click any 3D subassembly (or CTP fixture in Test Rig mode) to inspect its reconciled Sub-BOM mass, DXF plates, and Hardware-STO cutoff path. Press Esc to clear."
	insp_box.add_child(_inspector_body)

	_machine_details_box = VBoxContainer.new()
	_machine_details_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_machine_details_box.add_theme_constant_override("separation", 4)
	right_v.add_child(_machine_details_box)

	_machine_details_box.add_child(_section_hdr("Home-Fit & Odor Scorecard"))
	_scorecard_label = Label.new()
	_scorecard_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_scorecard_label.add_theme_font_size_override("font_size", 11)
	_scorecard_label.add_theme_color_override("font_color", Color(0.84, 0.90, 0.95))
	_machine_details_box.add_child(_scorecard_label)

	_machine_details_box.add_child(_section_hdr("Architecture Summary"))
	_summary_label = Label.new()
	_summary_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_summary_label.add_theme_font_size_override("font_size", 11)
	_summary_label.add_theme_color_override("font_color", Color(0.75, 0.82, 0.88))
	_machine_details_box.add_child(_summary_label)


func _build_rig_picker(parent: VBoxContainer, data: Dictionary) -> void:
	_rig_layout_box = VBoxContainer.new()
	_rig_layout_box.visible = false
	_rig_layout_box.add_theme_constant_override("separation", 5)
	parent.add_child(_rig_layout_box)
	_rig_layout_box.add_child(_section_hdr("Bench kit and residential decks"))
	var layouts := GridContainer.new()
	layouts.columns = 3
	_rig_layout_box.add_child(layouts)
	var modes := {"standalone": "Kit"}
	for mid in data.get("deck_fit_verification", {}):
		modes[mid + "_overlay"] = mid.to_upper()
	for mode in modes:
		var btn := _picker_button(modes[mode])
		btn.pressed.connect(func(): test_rig_layout_selected.emit(mode))
		layouts.add_child(btn)
		_rig_layout_buttons[mode] = btn

	_rig_overlay_box = VBoxContainer.new()
	_rig_layout_box.add_child(_rig_overlay_box)
	_cradle_controls = VBoxContainer.new()
	_rig_overlay_box.add_child(_cradle_controls)
	_rig_travel_label = _section_hdr("")
	_cradle_controls.add_child(_rig_travel_label)
	_rig_travel = HSlider.new()
	_rig_travel.min_value = 0
	_rig_travel.max_value = 100
	_rig_travel.step = 1
	_rig_travel.value_changed.connect(func(value: float): rig_travel_changed.emit(int(value)))
	_cradle_controls.add_child(_rig_travel)
	var poses := HBoxContainer.new()
	_cradle_controls.add_child(poses)
	for pose in ["rear", "center", "front"]:
		var btn := _picker_button(pose.capitalize())
		btn.pressed.connect(func(): rig_pose_selected.emit(pose))
		poses.add_child(btn)
		_rig_pose_buttons[pose] = btn
	_pad_coverage = PadCoverage.new()
	_cradle_controls.add_child(_pad_coverage)
	_build_opening_picker(data["gauge_blades_mm"])
	_rig_overlay_box.add_child(_section_hdr("Protocol targets"))
	var titles := ["Occupancy", "Paw clearance", "Mechanical response", "Heat and splash", "Odor control", "Proof load"]
	for i in range(titles.size()):
		var btn := _picker_button("CTP-0%d    ·    %s" % [i + 1, titles[i]])
		btn.pressed.connect(func(): rig_protocol_selected.emit(i))
		_rig_overlay_box.add_child(btn)
		_rig_protocol_buttons.append(btn)

	_rig_layout_box.add_child(_section_hdr("Inspect a fixture"))
	var fixtures := GridContainer.new()
	fixtures.columns = 2
	_rig_layout_box.add_child(fixtures)
	var names := ["Cradle", "Gap gauge", "Timer clamp", "Pedal adapter", "Splash stand", "Tracer shroud"]
	var parts: Array = data.get("fixtures", [])
	for i in range(parts.size()):
		var part: String = parts[i]["part_name"]
		var btn := _picker_button(names[i])
		btn.tooltip_text = parts[i]["title"]
		btn.pressed.connect(func(): rig_fixture_selected.emit(part))
		fixtures.add_child(btn)
		_rig_fixture_buttons[part] = btn

	var exit_btn := _picker_button("Exit test rig (T)")
	exit_btn.pressed.connect(func(): test_rig_toggled.emit(false))
	_rig_layout_box.add_child(exit_btn)


func _build_gauge_controls(parent: VBoxContainer) -> void:
	_gauge_modes = HBoxContainer.new()
	_gauge_modes.visible = false
	parent.add_child(_gauge_modes)
	var names := {"plan": "Plan", "tip": "Center tip", "row": "Center row"}
	for mode in names:
		var button := _picker_button(names[mode])
		button.pressed.connect(func(): gauge_mode_selected.emit(mode))
		_gauge_modes.add_child(button)
		_gauge_buttons[mode] = button
	_slot_modes = HBoxContainer.new()
	_slot_modes.visible = false
	parent.add_child(_slot_modes)
	_depth_button = _picker_button("Slot depth")
	_depth_button.pressed.connect(func(): gauge_mode_selected.emit("depth"))
	_slot_modes.add_child(_depth_button)
	_guard_button = _picker_button("Guard check")
	_guard_button.pressed.connect(func(): gauge_mode_selected.emit("guard"))
	_slot_modes.add_child(_guard_button)
	_zone_modes = HBoxContainer.new()
	_zone_modes.visible = false
	parent.add_child(_zone_modes)
	var apron_btn := _picker_button("Aprons")
	apron_btn.tooltip_text = "Inspect rear and front deck-end roller aprons against the Ø12 mm probe"
	apron_btn.pressed.connect(func(): rig_zone_selected.emit("apron_front"))
	_zone_modes.add_child(apron_btn)
	_rig_zone_buttons["apron"] = apron_btn
	var grate_btn := _picker_button("Grate")
	grate_btn.tooltip_text = "Inspect stationary rear potty_relief_grate slots & closed drum clearance"
	grate_btn.pressed.connect(func(): rig_zone_selected.emit("grate"))
	_zone_modes.add_child(grate_btn)
	_rig_zone_buttons["grate"] = grate_btn
	_apron_end_row = HBoxContainer.new()
	_apron_end_row.visible = false
	parent.add_child(_apron_end_row)
	var rear_btn := _picker_button("Rear end")
	rear_btn.pressed.connect(func(): rig_zone_selected.emit("apron_rear"))
	_apron_end_row.add_child(rear_btn)
	_rig_zone_buttons["rear"] = rear_btn
	var front_btn := _picker_button("Front end")
	front_btn.pressed.connect(func(): rig_zone_selected.emit("apron_front"))
	_apron_end_row.add_child(front_btn)
	_rig_zone_buttons["front"] = front_btn
	_gauge_box = VBoxContainer.new()
	_gauge_box.visible = false
	parent.add_child(_gauge_box)
	_depth_jumps = HBoxContainer.new()
	_gauge_box.add_child(_depth_jumps)
	for key in OpeningMap.SURFACES:
		var jump := _picker_button("")
		jump.add_theme_color_override("font_color", OpeningMap.COLORS[key])
		jump.tooltip_text = "Jump to the next slot with this result"
		jump.pressed.connect(func(): _opening_map.jump_to_surface(key))
		_depth_jumps.add_child(jump)
		_surface_buttons[key] = jump
	_guard_controls = HBoxContainer.new()
	_gauge_box.add_child(_guard_controls)
	_flip_button = _picker_button("Flip rod")
	_flip_button.pressed.connect(func(): gauge_mode_selected.emit("flip"))
	_guard_controls.add_child(_flip_button)
	_find_overlap = _picker_button("Find overlap")
	_find_overlap.tooltip_text = "Jump to the next affected slot with the 3 mm tip centered"
	_find_overlap.pressed.connect(func(): gauge_mode_selected.emit("find_overlap"))
	_guard_controls.add_child(_find_overlap)
	_guard_diagram = GuardCheck.new()
	_gauge_box.add_child(_guard_diagram)
	_gauge_diagram = GaugeApproach.new()
	_gauge_box.add_child(_gauge_diagram)
	_gauge_caption = _section_hdr("")
	_gauge_box.add_child(_gauge_caption)
	_gauge_slider = HSlider.new()
	_gauge_slider.step = 1
	_gauge_slider.max_value = 100
	_gauge_slider.value_changed.connect(func(v: float): gauge_progress_changed.emit(int(v)))
	_gauge_box.add_child(_gauge_slider)


func _build_opening_picker(blades: Array) -> void:
	_opening_controls = VBoxContainer.new()
	_rig_overlay_box.add_child(_opening_controls)
	var kinds := HBoxContainer.new()
	_opening_controls.add_child(kinds)
	for kind in ["gaps", "slots"]:
		var button := _picker_button(kind.capitalize())
		button.pressed.connect(func(): opening_selected.emit(kind, -1, _opening_map.selection["blade_index"]))
		kinds.add_child(button)
		_opening_kinds[kind] = button
	_opening_map = OpeningMap.new()
	_opening_map.picked.connect(func(index: int):
		var current := _opening_map.selection
		opening_selected.emit(current["kind"], index, current["blade_index"])
	)
	_opening_controls.add_child(_opening_map)
	var row := HBoxContainer.new()
	_opening_controls.add_child(row)
	for i in range(blades.size()):
		var button := _picker_button("%.1f mm" % blades[i][0])
		button.tooltip_text = "Blade thickness across the opening"
		button.pressed.connect(func():
			var current := _opening_map.selection
			opening_selected.emit(current["kind"], current["index"], i)
		)
		row.add_child(button)
		_blade_buttons.append(button)


func _show_opening(fit: Dictionary, opening: Dictionary, zone_mode: String = "") -> void:
	var screen: Dictionary = fit["opening_screen"]
	_opening_map.show_selection(fit, opening)
	var mode: String = opening.get("approach", {}).get("mode", "plan")
	var depth: bool = opening.get("approach", {}).has("depth_case")
	var guard: bool = opening.get("approach", {}).has("guard")
	_depth_button.text = "Slat top" if depth else "Slot depth"
	_guard_button.text = "Slat top" if guard else "Guard check"
	_guard_controls.visible = guard
	_guard_diagram.visible = guard
	_gauge_caption.visible = not guard
	_gauge_slider.visible = not guard
	_gauge_diagram.visible = not guard
	_depth_jumps.visible = depth
	if depth:
		var counts := {}
		for i in range(opening["group"].size()):
			var key := _opening_map.slot_surface(i)
			counts[key] = counts.get(key, 0) + 1
		for key in _surface_buttons:
			var button: Button = _surface_buttons[key]
			button.visible = counts.has(key)
			button.text = "%s · %d" % [OpeningMap.SURFACES[key], counts.get(key, 0)]
	for key in _gauge_buttons:
		_gauge_buttons[key].disabled = (key == mode and zone_mode.is_empty())
	var has_aprons := fit.has("roller_aprons")
	var has_grate := bool(fit.get("relief_grate", {}).get("present", false))
	_rig_zone_buttons["apron"].visible = has_aprons
	_rig_zone_buttons["grate"].visible = has_grate
	_rig_zone_buttons["apron"].disabled = zone_mode.begins_with("apron_")
	_rig_zone_buttons["grate"].disabled = zone_mode == "grate"
	_apron_end_row.visible = has_aprons and zone_mode.begins_with("apron_")
	_rig_zone_buttons["rear"].disabled = zone_mode == "apron_rear"
	_rig_zone_buttons["front"].disabled = zone_mode == "apron_front"
	if not zone_mode.is_empty():
		pass
	elif mode == "plan":
		_opening_detail.show_selection(opening)
	elif guard:
		_guard_diagram.show_opening(opening)
		_flip_button.text = "Flip rod to −Y" if opening["approach"]["guard"]["direction"] > 0 else "Flip rod to +Y"
	else:
		var state: Dictionary = opening["approach"]
		_gauge_diagram.show_opening(opening)
		_gauge_slider.set_value_no_signal(state["progress"])
		_gauge_caption.text = "Lower gauge   ·   %d%% of approach" % state["progress"]
	for kind in _opening_kinds:
		var button: Button = _opening_kinds[kind]
		var count := int(screen[kind]["count"])
		button.text = "%s   %d" % [kind.capitalize(), count]
		button.disabled = (kind == opening["kind"] and zone_mode.is_empty()) or count == 0
		button.visible = count > 0
	for i in range(_blade_buttons.size()):
		_blade_buttons[i].disabled = i == opening["blade_index"] and zone_mode.is_empty()
	if zone_mode == "grate":
		var gr: Dictionary = fit["relief_grate"]
		_rig_note.text = "Rear grate X %.0f..%.0f mm · %.0f mm 3D vs %.0f mm DXF\nStationary relief zone · unmeasured" % [
			float(gr["grate_x_mm"][0]), float(gr["grate_x_mm"][1]), float(gr["grate_thickness_mm"]), float(gr["dxf_thickness_mm"])
		]
		return
	if zone_mode.begins_with("apron_"):
		var end := zone_mode.trim_prefix("apron_")
		var e: Dictionary = fit["roller_aprons"][end]
		_rig_note.text = "%s roller X %.0f..%.0f mm · Ø%.0f mm\nY = 0 centerline · probe access unmeasured" % [
			end.capitalize(), float(e["roller_x_mm"][0]), float(e["roller_x_mm"][1]), float(e["roller_diameter_mm"])
		]
		return
	var center: Vector2 = opening["rect"].get_center()
	var note := "X %.1f   ·   Y %.1f mm" % [center.x, center.y]
	if opening["kind"] == "gaps":
		note += "   ·   Step %.2f mm" % opening["step"]
	else:
		note += "   ·   Internal slot"
	if guard:
		_rig_note.text = note + "\nSelected tip   ·   %.0f mm above slat" % opening["approach"]["above"]
		return
	if depth:
		_rig_note.text = note + "\nDashed line   ·   %.1f mm underside limit" % opening["depth_data"]["slat_thickness_mm"]
		return
	_rig_note.text = note + ("\nPlan only. Probe access is unverified." if mode == "plan" else "\nSlat tops only. No insertion test.")


func _build_hil_picker(machines: Array, scenarios: Array) -> void:
	_hil_controls_box.add_child(_section_hdr("Browse by machine"))
	var grid := GridContainer.new()
	grid.columns = 3
	_hil_controls_box.add_child(grid)
	for machine in machines:
		var mid: String = machine["machine_id"]
		for i in range(scenarios.size()):
			if scenarios[i]["machine_id"] == mid:
				var btn := _picker_button(str(machine["code"]))
				btn.tooltip_text = machine["display_name"]
				btn.pressed.connect(func(): hil_scenario_selected.emit(i))
				grid.add_child(btn)
				_hil_machine_buttons[mid] = btn
				break

	_hil_cases_hdr = _section_hdr("Fault scenarios")
	_hil_controls_box.add_child(_hil_cases_hdr)
	_hil_cases_scroll = ScrollContainer.new()
	_hil_cases_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_hil_cases_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_hil_cases_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hil_controls_box.add_child(_hil_cases_scroll)
	var hil_cases_pad := MarginContainer.new()
	hil_cases_pad.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hil_cases_pad.add_theme_constant_override("margin_right", 6)
	_hil_cases_scroll.add_child(hil_cases_pad)
	var hil_cases_box := VBoxContainer.new()
	hil_cases_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hil_cases_box.add_theme_constant_override("separation", 3)
	hil_cases_pad.add_child(hil_cases_box)
	for i in range(scenarios.size()):
		var sc: Dictionary = scenarios[i]
		var btn := _picker_button("%s   ·   %s" % [sc["scenario_id"], sc["short_title"]])
		btn.tooltip_text = sc["title"]
		btn.pressed.connect(func(): hil_scenario_selected.emit(i))
		hil_cases_box.add_child(btn)
		_hil_case_buttons.append(btn)
		_hil_machine_ids.append(sc["machine_id"])

	_hil_controls_box.add_child(_section_hdr("Pause at an event"))
	for sc in scenarios:
		var events := VBoxContainer.new()
		_hil_controls_box.add_child(events)
		_hil_events.append(events)
		var btn_entries: Array = []
		_hil_event_buttons.append(btn_entries)
		var samples: Array = sc["trace_samples"]
		if samples.size() < 2:
			continue
		var axis: String = sc["trace_x_key"]
		var start := float(samples[0][axis])
		var end := float(samples[-1][axis])
		var onset := float(sc["fault_onset_x"])
		var onset_lbl: String = str(sc.get("fault_onset_label", "Fault injected")).strip_edges()
		if onset_lbl.is_empty():
			onset_lbl = "Fault injected"
		var markers: Dictionary = {"Start": start}
		if onset > start:
			markers[onset_lbl] = onset
		var extra: Dictionary = sc.get("events", {})
		for label in extra:
			markers[str(label)] = float(extra[label])
		markers["End"] = end
		for label in markers:
			var stamp: float = float(markers[label])
			var progress := (stamp - start) / maxf(end - start, 1e-9)
			var btn := _picker_button("%s    ·    %s %s" % [label, stamp, sc["trace_x_unit"]])
			btn.tooltip_text = btn.text
			btn.pressed.connect(func():
				hil_play_toggled.emit(false)
				hil_progress_changed.emit(progress)
				if _hil_play_btn != null:
					_hil_play_btn.grab_focus()
			)
			btn.name = label
			events.add_child(btn)
			btn_entries.append({"btn": btn, "progress": progress})
	var exit_btn := _picker_button("Exit console (Esc)")
	exit_btn.pressed.connect(func(): hil_console_toggled.emit(false))
	_hil_controls_box.add_child(exit_btn)


func _picker_button(label: String) -> Button:
	var btn := Button.new()
	btn.text = label
	btn.clip_text = true
	btn.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	btn.custom_minimum_size = Vector2(0, 25)
	btn.add_theme_color_override("font_disabled_color", Color(0.42, 0.88, 1.0))
	var active := StyleBoxFlat.new()
	active.bg_color = Color(0.08, 0.23, 0.31)
	active.set_corner_radius_all(3)
	btn.add_theme_stylebox_override("disabled", active)
	btn.add_theme_font_size_override("font_size", 12)
	btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return btn


func _sync_hil_picker(idx: int, mid: String) -> void:
	if _hil_visible_index == idx:
		return
	_hil_visible_index = idx
	for key in _hil_machine_buttons:
		_hil_machine_buttons[key].disabled = key == mid
	var visible_cases := 0
	for i in range(_hil_case_buttons.size()):
		var show_case := _hil_machine_ids[i] == mid
		_hil_case_buttons[i].visible = show_case
		_hil_case_buttons[i].disabled = i == idx
		_hil_events[i].visible = i == idx
		if show_case:
			visible_cases += 1
	if _hil_cases_hdr != null:
		_hil_cases_hdr.text = "Fault scenarios (%d)" % visible_cases
	if _hil_cases_scroll != null:
		# Cap Fault scenarios at 5 rows (140 px) so 7-event cases + Exit console stay above the fold at 1280x720.
		_hil_cases_scroll.custom_minimum_size = Vector2(0, mini(visible_cases * 28, 140))
		if idx >= 0 and idx < _hil_case_buttons.size():
			_hil_cases_scroll.call_deferred("ensure_control_visible", _hil_case_buttons[idx])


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
	test_rig_on: bool = false,
	rig_layout: String = "standalone",
	build_guide_on: bool = false,
	bg_stage_idx: int = 0,
	bg_stage_total: int = 0,
	print_kit_on: bool = false,
	deck_folded_val: bool = false,
	can_fold_deck: bool = false,
	hil_console_on: bool = false,
	hil_idx: int = 0,
	hil_total: int = 0,
	hil_playing: bool = false,
	hil_progress: float = 0.65,
	has_walk_key: bool = false,
) -> void:
	var static_mode: bool = test_rig_on or build_guide_on or print_kit_on or hil_console_on
	_showroom_btn.set_pressed_no_signal(showroom)
	_test_rig_btn.set_pressed_no_signal(test_rig_on)
	_build_guide_btn.set_pressed_no_signal(build_guide_on)
	_print_kit_btn.set_pressed_no_signal(print_kit_on)
	_hil_btn.set_pressed_no_signal(hil_console_on)
	_rig_layout_box.visible = test_rig_on
	for rmode in _rig_layout_buttons.keys():
		(_rig_layout_buttons[rmode] as Button).disabled = (rmode == rig_layout)
	_hil_controls_box.visible = hil_console_on
	_live_controls.visible = not (hil_console_on or test_rig_on)
	if not test_rig_on:
		_rig_profile.visible = false
		_opening_detail.visible = false
		_zone_diagram.visible = false
		_gauge_modes.visible = false
		_slot_modes.visible = false
		_zone_modes.visible = false
		_apron_end_row.visible = false
		_depth_button.visible = false
		_guard_button.visible = false
		_gauge_box.visible = false
		_rig_note.visible = false
	if _hil_panel_box != null:
		_hil_panel_box.visible = hil_console_on
	if hil_console_on:
		_sync_hil_picker(hil_idx, machine_id)
		var htot: int = maxi(hil_total, 1)
		_hil_last_idx = hil_idx
		_hil_last_total = htot
		if _hil_selector.item_count > 0:
			_hil_selector.select(clampi(hil_idx, 0, _hil_selector.item_count - 1))
		_hil_prev_btn.disabled = (hil_idx <= 0)
		_hil_next_btn.disabled = (hil_idx >= htot - 1)
		_hil_play_btn.set_pressed_no_signal(hil_playing)
		_hil_play_btn.text = "Pause (Space)" if hil_playing else "Play (Space)"
		_hil_scrubber.set_value_no_signal(clampf(hil_progress, 0.0, 1.0))
		if hil_idx >= 0 and hil_idx < _hil_event_buttons.size():
			var ev_list: Array = _hil_event_buttons[hil_idx]
			var best_idx := -1
			var best_diff := 1e-6
			for i in range(ev_list.size()):
				var diff := absf(hil_progress - float(ev_list[i]["progress"]))
				if diff < best_diff:
					best_diff = diff
					best_idx = i
			for i in range(ev_list.size()):
				(ev_list[i]["btn"] as Button).disabled = (i == best_idx)
	_build_guide_box.visible = build_guide_on
	if build_guide_on:
		var total_safe: int = maxi(bg_stage_total, 1)
		_bg_stage_label.text = "Stage %d / %d" % [bg_stage_idx + 1, total_safe]
		_bg_prev_btn.disabled = (bg_stage_idx <= 0)
		_bg_next_btn.disabled = (bg_stage_idx >= total_safe - 1)
		for bmid in _bg_machine_buttons.keys():
			(_bg_machine_buttons[bmid] as Button).disabled = (bmid == machine_id)
	if _telemetry_box != null:
		_telemetry_box.visible = not static_mode
	if _machine_details_box != null:
		_machine_details_box.visible = not (print_kit_on or hil_console_on or test_rig_on)
	_explode_slider.set_value_no_signal(exploded_val)
	_explode_slider.editable = (not deck_folded_val) and (not build_guide_on) and (not hil_console_on)
	_cutaway_btn.set_pressed_no_signal(cutaway_val)
	_cutaway_btn.disabled = print_kit_on
	_fold_deck_btn.set_pressed_no_signal(deck_folded_val)
	_fold_deck_btn.disabled = (not can_fold_deck) or static_mode or showroom
	_envelope_btn.disabled = static_mode or deck_folded_val
	_airflow_btn.disabled = static_mode
	_fit_banner.visible = not static_mode
	_auto_btn.set_pressed_no_signal(auto_val)
	_auto_btn.disabled = static_mode
	_speed_slider.max_value = max_speed_mps
	_speed_slider.set_value_no_signal(clampf(target_speed_mps, _speed_slider.min_value, max_speed_mps))
	_speed_slider.editable = not static_mode
	_speed_label.text = "Walk Pace: %.1f / %.1f m/s" % [_speed_slider.value, max_speed_mps]
	for pname in _phase_buttons.keys():
		(_phase_buttons[pname] as Button).disabled = static_mode
	for fkey in _fault_checks.keys():
		var fcb: CheckBox = _fault_checks[fkey]
		if faults.has(fkey):
			fcb.set_pressed_no_signal(bool(faults[fkey]))
		fcb.disabled = static_mode or (fkey == "walk_key_out" and not has_walk_key)
	for mid in _machine_buttons.keys():
		(_machine_buttons[mid] as Button).disabled = (mid == machine_id and not showroom and not static_mode)
	for sid in _dog_buttons.keys():
		(_dog_buttons[sid] as Button).disabled = static_mode or (sid == dog_size_id)


func update_inspector_part(part_info: Dictionary, machine_code: String) -> void:
	if part_info.is_empty():
		_inspector_title.text = "Subassembly BOM & STO Inspector"
		_inspector_clear_btn.visible = false
		_inspector_body.text = "Click any 3D subassembly on %s to inspect its reconciled Sub-BOM mass, DXF plates, and Hardware-STO cutoff path. Press Esc to clear." % machine_code
		return

	_inspector_title.text = "Selected: %s (%s)" % [str(part_info.get("display_name", "")), machine_code]
	_inspector_clear_btn.visible = true
	var lines: Array[String] = []
	lines.append("CAD Node: %s | Sub-BOM Mass: %.2f kg" % [
		str(part_info.get("part_name", "")),
		float(part_info.get("sub_bom_mass_kg", 0.0)),
	])
	var parts: Array = part_info.get("sub_bom_parts", [])
	for item in parts:
		lines.append(" • %dx %s (%s, %.2f kg)" % [
			int(item.get("qty", 1)),
			str(item.get("name", "")),
			str(item.get("material", "")),
			float(item.get("est_mass_kg", 0.0)),
		])
	var dxfs: Array = part_info.get("dxf_plates", [])
	if not dxfs.is_empty():
		lines.append("CNC/Laser DXFs: " + ", ".join(dxfs))
	lines.append("Safety [%s]: %s" % [
		str(part_info.get("safety_domain", "")),
		str(part_info.get("sto_chain_note", "")),
	])
	var ctps: Array = part_info.get("ctp_protocols", [])
	if not ctps.is_empty():
		lines.append("Bench Protocols: %s (unmeasured)" % ", ".join(ctps))
	_inspector_body.text = "\n".join(lines)


func _rig_metric(metric: Dictionary) -> String:
	var label := str(metric["metric_id"]).replace("_", " ")
	var unit := str(metric["unit"])
	if metric["kind"] == "bool_true":
		if metric["metric_id"] == "nogo_4mm_probe_blocked":
			return "4 mm no-go blade must be blocked"
		if label.ends_with(" zero"):
			return "No " + label.trim_suffix(" zero")
		return label.capitalize().replace("Epdm", "EPDM") + "  ·  required"
	var limit = metric["limit"]
	var value := ""
	if metric["kind"] == "range":
		value = "%s–%s" % [limit[0], limit[1]]
	else:
		value = ("≤ " if metric["kind"] == "max" else "≥ ") + str(limit)
	label = label.trim_suffix(" " + unit.to_lower().replace("/", " ")).trim_suffix(" mps")
	label = label.capitalize().replace("Sto ", "STO ").replace("Dom Act", "DOM-ACT")
	return "%s   %s %s" % [label, value, "°C" if unit == "C" else unit]


static func _is_lower_snake_token(token: String) -> bool:
	if token.is_empty() or "_" not in token:
		return false
	for i in range(token.length()):
		var c := token.unicode_at(i)
		var is_lower := c >= 97 and c <= 122
		var is_digit := c >= 48 and c <= 57
		if not (is_lower or is_digit or c == 95):
			return false
	return true


static func _humanize_criteria(raw: String) -> String:
	var out := ""
	var pos := 0
	while pos < raw.length():
		var open := raw.find("(", pos)
		if open < 0:
			out += raw.substr(pos)
			break
		var close := raw.find(")", open + 1)
		if close < 0:
			out += raw.substr(pos)
			break
		out += raw.substr(pos, open - pos + 1)
		var inner := raw.substr(open + 1, close - open - 1)
		out += inner.replace("_", " ") if _is_lower_snake_token(inner) else inner
		out += ")"
		pos = close + 1
	return out


func update_inspector_fixture(info: Dictionary, data: Dictionary, mid: String, pose: Dictionary, index: int, opening: Dictionary, zone_mode: String = "") -> void:
	var fit: Dictionary = data["deck_fit_verification"].get(mid, {})
	var overlay := not fit.is_empty() and not pose.is_empty()
	var capacity := float(data["max_ballast_proof_mass_kg"])
	var part: String = info.get("part_name", "")
	var rows: Array = data["ctp_protocol_matrix"]
	var inspecting := overlay and not opening.is_empty()
	var zone_active := inspecting and not zone_mode.is_empty() and (
		(zone_mode == "grate" and bool(fit.get("relief_grate", {}).get("present", false)))
		or (zone_mode.begins_with("apron_") and fit.has("roller_aprons"))
	)
	var ff: Dictionary = fit.get("fixture_fits", {})
	var fixture_diag := ""
	if overlay and not inspecting:
		if FIXTURE_FIT_KEYS.has(part) and ff.has(FIXTURE_FIT_KEYS[part]):
			fixture_diag = FIXTURE_FIT_KEYS[part]
		elif index >= 0 and index < rows.size() and str(rows[index].get("test_id", "")) == "CTP-05" and ff.has("plenum_shroud"):
			fixture_diag = "plenum_shroud"
	_rig_overlay_box.visible = overlay
	_cradle_controls.visible = overlay and not inspecting
	_rig_profile.visible = _cradle_controls.visible and fixture_diag.is_empty()
	_opening_controls.visible = inspecting
	_gauge_modes.visible = inspecting
	_slot_modes.visible = inspecting and opening.has("depth_data")
	_zone_modes.visible = inspecting and (fit.has("roller_aprons") or bool(fit.get("relief_grate", {}).get("present", false)))
	_depth_button.visible = _slot_modes.visible
	_guard_button.visible = _slot_modes.visible and opening.has("guard_data")
	_gauge_box.visible = inspecting and opening.has("approach") and not zone_active
	_opening_detail.visible = inspecting and not _gauge_box.visible and not zone_active
	_zone_diagram.visible = zone_active or not fixture_diag.is_empty()
	if not inspecting:
		_apron_end_row.visible = false
	_rig_note.visible = overlay
	_rig_blocked = overlay and not fit["proof_within_capacity"]
	if inspecting:
		_show_opening(fit, opening, zone_mode if zone_active else "")
		if zone_active:
			_zone_diagram.show_zone(zone_mode, mid, fit)
	elif overlay:
		_rig_travel.set_value_no_signal(pose["step"])
		_rig_travel_label.text = "Travel %d%%   ·   X %.1f mm   ·   [ / ]" % [pose["step"], pose["center_x_mm"]]
		_pad_coverage.show_pose(pose)
		if not fixture_diag.is_empty():
			_zone_diagram.show_zone(fixture_diag, mid, fit)
			_rig_note.text = "Static CAD fixture fit · %s\nBench measurements remain unmeasured." % mid.to_upper()
		else:
			_rig_profile.show_pose(fit, pose, capacity)
			_rig_note.text = "Profile clearance   ·   %.0f × %.0f mm (L × W)\nEmpty cradle only. Contact is unverified." % [
				fit["length_clearance_mm"], fit["width_clearance_mm"]
			]
	for key in _rig_pose_buttons:
		_rig_pose_buttons[key].disabled = PadCoverage.PRESETS[key] == pose.get("step", -1)
	for key in _rig_fixture_buttons:
		_rig_fixture_buttons[key].disabled = key == part
	for i in range(_rig_protocol_buttons.size()):
		_rig_protocol_buttons[i].disabled = i == index

	_inspector_clear_btn.visible = not info.is_empty() or index >= 0
	var lines: Array[String] = []
	if zone_active:
		if zone_mode == "grate":
			var gr: Dictionary = fit["relief_grate"]
			_inspector_title.text = "%s   ·   Rear relief grate" % mid.to_upper()
			lines.append("%d slots at %.3f × %.0f mm in 3D vs %d × %.1f × %.0f mm DXF (%s)." % [
				int(gr["slot_count"]), float(gr["slot_width_x_mm"]), float(gr["slot_span_y_mm"]),
				int(gr["dxf_slot_count"]), float(gr["dxf_slot_width_x_mm"]), float(gr["dxf_slot_span_y_mm"]),
				str(gr["dxf_plate_id"])
			])
			lines.append("Closed rotary drum sits %.3f mm below grate underside (%.3f mm to end flange)." % [
				float(gr["clearance_to_drum_core_mm"]), float(gr["clearance_to_drum_flange_mm"])
			])
			var dt := ZoneFitDiagramScript.grate_thickness_delta(gr)
			var grate_dxf_match := ZoneFitDiagramScript.grate_dxf_match(gr)
			if float(gr.get("plenum_overlap_x_mm", 0.0)) > 0.0:
				lines.append("CAD overlap: carbon_plenum_housing intrudes %.1f mm into the rear grate edge." % float(gr["plenum_overlap_x_mm"]))
			elif grate_dxf_match:
				lines.append("0.0 mm carbon-plenum overlap · 3D grate (%.1f mm thick) matches DXF plate." % float(gr["grate_thickness_mm"]))
			else:
				lines.append("DXF delta: width %+.2f mm, span %+.1f mm, thickness %+.1f mm." % [
					float(gr.get("width_delta_vs_dxf_mm", 0.0)),
					float(gr.get("span_delta_vs_dxf_mm", 0.0)),
					dt,
				])
			lines.append("All slots admit both the 4.0 mm blade and Ø12.0 mm probe rod. Review separately from walking slat gaps.")
		else:
			var end := zone_mode.trim_prefix("apron_")
			var e: Dictionary = fit["roller_aprons"][end]
			var obs: Dictionary = e["nearest_obstacle"]
			_inspector_title.text = "%s   ·   %s roller apron" % [mid.to_upper(), end.capitalize()]
			var cor_clr = e.get("slat_corner_clearance_mm", null)
			if float(e.get("solid_overlap_mm", 0.0)) > 0.0:
				lines.append("CAD SOLID OVERLAP: %s intersects the Ø%.0f mm roller by %.1f mm." % [
					str(obs["label"]), float(e["roller_diameter_mm"]), float(e["solid_overlap_mm"])
				])
				lines.append("Top gap from last slat to apron is %.1f mm over the exposed roller." % float(e["slat_to_obstacle_gap_mm"]))
			elif e.get("slat_to_obstacle_gap_mm") == null:
				lines.append("Open deck end: no front roller apron at deck height. Roller extends %.2f mm past front slat." % float(e["exposed_roller_x_mm"]))
			elif cor_clr != null and float(cor_clr) < 0.0:
				lines.append("SLAT WRAP INTERFERENCE: moving slat corner clears %s by %+.2f mm (entry gap %.2f mm)." % [
					str(obs["label"]), float(cor_clr), float(e["slat_to_obstacle_gap_mm"])
				])
			elif not bool(e.get("admits_12mm_probe", true)):
				lines.append("Covered apron blocks Ø12 mm probe: %s leaves %.2f mm entry gap (%+.2f mm slat-corner / %+.2f mm roller clearance, 0.0 mm solid overlap)." % [
					str(obs["label"]), float(e["slat_to_obstacle_gap_mm"]),
					float(cor_clr) if cor_clr != null else 0.0, float(e["roller_to_obstacle_gap_mm"])
				])
				if e.get("wash_bar_to_roller_gap_mm") != null:
					lines.append("Under-deck wash bar clears the rear roller by %.1f mm." % float(e["wash_bar_to_roller_gap_mm"]))
			else:
				lines.append("%s leaves %.2f mm from the outermost slat (%+.2f mm from roller edge; %.2f mm exposed roller)." % [
					str(obs["label"]), float(e["slat_to_obstacle_gap_mm"]), float(e["roller_to_obstacle_gap_mm"]), float(e["exposed_roller_x_mm"])
				])
				if e.get("wash_bar_to_roller_gap_mm") != null:
					lines.append("Under-deck wash bar clears the rear roller by %.1f mm." % float(e["wash_bar_to_roller_gap_mm"]))
			lines.append("Static centerline mesh check only. Physical roller-apron probe rejection remains unmeasured.")
	elif _gauge_box.visible and _guard_controls.visible:
		var check: Dictionary = opening["approach"]["guard"]
		_inspector_title.text = "%s   ·   Slot %d   ·   %.1f mm tip" % [mid.to_upper(), opening["index"] + 1, opening["blade"][0]]
		if check["hits"].is_empty():
			lines.append("The rod misses both side parts in this pose. Find overlap selects an affected slot and centers the 3 mm tip.")
		else:
			lines.append("The rod already intersects the side guard at the start. Flip the gauge or center the row to compare.")
		lines.append("Blue marks the guard, violet the post. Red marks overlap on the map and rod.")
		lines.append("Rod only. Grip access and the roller-apron test remain unverified.")
	elif _gauge_box.visible and _depth_jumps.visible:
		_inspector_title.text = "%s   ·   Slot %d   ·   %.1f mm tip" % [mid.to_upper(), opening["index"] + 1, opening["blade"][0]]
		var result: Dictionary = opening["approach"]["depth_case"]
		if result["contacts"].is_empty():
			lines.append("All three tips clear the belt and frame until the selected tip reaches the underside limit.")
		for hit in result["contacts"]:
			var surface: String = {"belt": "roller", "frame": "frame crossbar", "slat": "slat top"}[hit["surface"]]
			var location := "" if hit["surface"] == "slat" else ", %.3f mm below the slat top" % hit["surface_depth_mm"]
			lines.append("First touch   ·   %.1f mm blade on the %s%s." % [hit["blade_mm"], surface, location])
		lines.append("Static model of blade tips only. Handle and guards excluded. Hardware unmeasured.")
	elif _gauge_box.visible:
		_inspector_title.text = "%s   ·   CTP-02 gauge approach" % mid.to_upper()
		var target: float = opening["blade"][0]
		lines.append("Selected tip   %.1f mm    ·    %s %d" % [
			target, "Slot" if opening["kind"] == "slots" else "Gap", opening["index"] + 1])
		lines.append("Center tip aligns the selected blade. Center row aligns the middle blade along the opening.")
		lines.append("The gauge stops at first touch or when the selected tip reaches the upper plane. Edge contact counts.")
		lines.append("Only the belt and gauge are shown. Physical probe access is unverified.")
	elif overlay and index >= 0:
		var row: Dictionary = rows[index]
		var assignment: Dictionary = row["by_machine"][mid]
		_inspector_title.text = "%s   ·   %s targets" % [mid.to_upper(), row["test_id"]]
		if inspecting:
			var screen: Dictionary = fit["opening_screen"]
			lines.append("Widest slat gap   %.1f mm    ·    Target ≤ %.1f mm" % [
				screen["max_gap_width_mm"], screen["slat_gap_limit_mm"]])
			if screen["slots"]["count"] > 0:
				var clear: int = screen["slots"]["by_blade"][-1]["clear"]
				lines.append("The 4 mm blade outline clears %d internal slots in plan. Review these separately from slat gaps." % clear)
		elif assignment.has("fixture_blocker"):
			lines.append(assignment["fixture_blocker"])
		else:
			lines.append(_humanize_criteria(str(row[mid + "_criteria"])))
		for m in assignment["metrics"]:
			if inspecting and m["metric_id"] == "max_slat_gap_mm":
				continue  # The first line already compares this target with the mesh.
			lines.append("• " + _rig_metric(m))
		for fixture in data["fixtures"]:
			if fixture["part_name"] in assignment["rig_fixtures"]:
				lines.append("↳ " + str(fixture["title"]))
		for fpart in FIXTURE_FIT_KEYS:
			var fkey: String = FIXTURE_FIT_KEYS[fpart]
			if fpart in assignment["rig_fixtures"] and ff.has(fkey):
				lines.append("%s CAD fit: %s" % [FIXTURE_FIT_LABELS[fpart], str(ff[fkey]["summary"])])
	elif not info.is_empty():
		_inspector_title.text = info["title"]
		var b: Dictionary = info["bounds_mm"]
		lines.append("%.0f × %.0f × %.0f mm   ·   %.2f kg estimated" % [
			b["size_x"], b["size_y"], b["size_z"], info["est_mass_kg"]
		])
		lines.append(info["process"])
		if overlay:
			var assigned: Array[String] = []
			for row in rows:
				if part in row["by_machine"][mid]["rig_fixtures"]:
					assigned.append(row["test_id"])
			lines.append("%s assignments   ·   %s" % [
				mid.to_upper(), ", ".join(assigned) if not assigned.is_empty() else "None"
			])
			if FIXTURE_FIT_KEYS.has(part) and ff.has(FIXTURE_FIT_KEYS[part]):
				lines.append("CAD fit: " + str(ff[FIXTURE_FIT_KEYS[part]]["summary"]))
		else:
			lines.append(", ".join(info["protocols"]))
		if part != "occupancy_dummy_ballast_cradle" or not _rig_blocked:
			lines.append(info["purpose"])
		else:
			lines.append(rows[5]["by_machine"][mid]["fixture_blocker"])
	else:
		_inspector_title.text = "Six fixtures   ·   %.2f kg unloaded" % data["portable_kit_mass_kg"]
		lines.append("Select a fixture to inspect its dimensions and purpose. Choose a residential deck to compare the projected pad gaps and protocol targets.")
		lines.append("Modeled proof ballast limit   ·   %.1f kg" % capacity)
	_inspector_body.text = "\n\n".join(lines)


func update_inspector_build_guide(stage_info: Dictionary, bg_meta: Dictionary, machine_code: String) -> void:
	_inspector_clear_btn.visible = false
	if stage_info.is_empty():
		_inspector_title.text = "Interactive Build Guide (%s)" % machine_code
		_inspector_body.text = "No build manual for %s. Select a machine (D01–D06) from the Build Guide stepper." % machine_code
		return

	var snum: int = int(stage_info.get("stage_num", 1))
	var scnt: int = int(bg_meta.get("stage_count", 1))
	var sid: String = str(stage_info.get("stage_id", ""))
	var has_dxf: bool = bool(bg_meta.get("has_dxf_pack", str(bg_meta.get("cad_revision", "")) != "concept_v1"))
	var has_kit: bool = bool(bg_meta.get("has_printable_kit", str(bg_meta.get("cad_revision", "")) != "concept_v1"))
	_inspector_title.text = "Stage %d/%d · %s (%s)" % [snum, scnt, sid, machine_code]

	var lines: Array[String] = []
	lines.append("[%s] %s" % [sid, str(stage_info.get("title", ""))])
	var warn: String = str(bg_meta.get("mains_safety_warning", "")).strip_edges()
	if not warn.is_empty():
		lines.append("Safety Warning: " + warn)
	var active: Array = stage_info.get("active_parts", [])
	lines.append("Highlighted 3D Parts: %s" % ", ".join(active))

	var dxfs: Array = stage_info.get("dxf_plates", [])
	var empty_dxf: String = "None (wiring / check stage)" if has_dxf else "None (commercial concept; no residential DXF pack)"
	lines.append("DXF Plates: %s" % (empty_dxf if dxfs.is_empty() else ", ".join(dxfs)))

	var stls: Array = stage_info.get("printable_parts", [])
	var empty_stl: String = "None" if has_kit else "None (commercial concept; no desktop-FDM kit)"
	lines.append("Desktop-FDM STLs: %s" % (empty_stl if stls.is_empty() else ", ".join(stls)))

	var joints: Array = stage_info.get("fastener_joints", [])
	if not joints.is_empty():
		lines.append("Fastener Torques (unmeasured):")
		for j in joints:
			lines.append(" • %s: %dx %s @ %.1f N*m" % [
				str(j.get("joint_id", "")),
				int(j.get("qty", 1)),
				str(j.get("fastener_callout", "")),
				float(j.get("recommended_torque_nm", 0.0)),
			])

	var stacks: Array = stage_info.get("tolerance_checks", [])
	if not stacks.is_empty():
		lines.append("Tolerance Stack Checks:")
		for t in stacks:
			var wc: Array = t.get("wc_range_mm", [0.0, 0.0])
			var nom_v: float = float(t.get("nominal_mm", 0.0))
			var wc0: float = float(wc[0])
			var wc1: float = float(wc[1])
			var fmt_s: String = " • %s: %.3f mm nom (WC %.3f..%.3f mm)" if (absf(nom_v) < 0.1 or absf(wc1) < 0.1) else " • %s: %.2f mm nom (WC %.2f..%.2f mm)"
			lines.append(fmt_s % [str(t.get("stack_id", "")), nom_v, wc0, wc1])

	var steps: Array = stage_info.get("instructions", [])
	if not steps.is_empty():
		lines.append("Assembly Steps:")
		for i in range(steps.size()):
			lines.append(" %d. %s" % [i + 1, str(steps[i])])

	var wires: int = int(bg_meta.get("electrical_wire_count", 0))
	var links: int = int(bg_meta.get("mechanical_linkage_count", 0))
	lines.append("Harness: %d electrical wires | %d mechanical linkages · %s" % [
		wires,
		links,
		str(bg_meta.get("cad_revision", "Rev C")),
	])
	_inspector_body.text = "\n".join(lines)


func update_inspector_printable_part(part_info: Dictionary, kit_meta: Dictionary) -> void:
	var vol: Array = kit_meta.get("fdm_build_volume_mm", [250.0, 210.0, 210.0])
	var pcnt: int = int(kit_meta.get("part_count", 12))
	if part_info.is_empty():
		_inspector_title.text = "%d-Part Desktop-FDM Printable Kit" % pcnt
		_inspector_clear_btn.visible = false
		_inspector_body.text = (
			"All %d single-body binary STLs (%d tris, 0 degenerate tris) sit at Z=0 inside a %.0f × %.0f × %.0f mm desktop FDM envelope.\n"
			+ "Click any 3D part on the platter to move the green FDM cage and inspect material, walls, infill & fit notes.\n\n"
			+ "%s"
		) % [
			pcnt,
			int(kit_meta.get("total_triangles", 15008)),
			float(vol[0]),
			float(vol[1]),
			float(vol[2]),
			str(kit_meta.get("fdm_vs_cnc_fit_note", "")),
		]
		return

	_inspector_title.text = "FDM Part: %s" % str(part_info.get("title", ""))
	_inspector_clear_btn.visible = true
	var b: Dictionary = part_info.get("bounds_mm", {})
	var pr: Dictionary = part_info.get("print_profile", {})
	var sup_txt: String = "Tree supports" if bool(pr.get("supports_required", false)) else "No supports"
	var lines: Array[String] = [
		"Part: %s (%s | Qty %dx)" % [
			str(part_info.get("part_name", "")),
			str(part_info.get("machine_id", "")).to_upper(),
			int(part_info.get("qty_per_unit", 1)),
		],
		"Material: %s | Profile: %.2f mm, %d walls, %d%% infill (%s)" % [
			str(part_info.get("material", "")),
			float(pr.get("layer_height_mm", 0.2)),
			int(pr.get("perimeters", 4)),
			int(pr.get("infill_pct", 50)),
			sup_txt,
		],
		"Bounds: %.1f × %.1f × %.1f mm (Fits <= %.0f × %.0f × %.0f mm)" % [
			float(b.get("size_x", 0.0)),
			float(b.get("size_y", 0.0)),
			float(b.get("size_z", 0.0)),
			float(vol[0]),
			float(vol[1]),
			float(vol[2]),
		],
		"Mesh: %d tris | %d degenerate | %d manifold body (Z=0)" % [
			int(part_info.get("triangle_count", 0)),
			int(part_info.get("degenerate_triangle_count", 0)),
			int(part_info.get("connected_components", 1)),
		],
		"Purpose: %s" % str(part_info.get("purpose", "")),
	]
	if str(part_info.get("part_name", "")) == "d05_weight_interlock_latch_14mm":
		lines.append("Fit Note: " + str(kit_meta.get("fdm_vs_cnc_fit_note", "")))
	lines.append("Status: simulation_only · hardware_status: unmeasured")
	_inspector_body.text = "\n".join(lines)


func update_inspector_hil(scenario: Dictionary, progress: float, hil_idx: int = -1, hil_total: int = -1) -> void:
	_inspector_clear_btn.visible = false
	if _hil_panel != null:
		_hil_panel.set_scenario(scenario, progress)
	if scenario.is_empty():
		_inspector_title.text = "Safety HIL Console"
		_inspector_body.text = "No HIL scenario loaded."
		return
	var eff_idx := _hil_last_idx if hil_idx < 0 else hil_idx
	var htot := maxi(_hil_last_total if hil_total < 0 else hil_total, 1)
	if _hil_scrub_label != null:
		var xk: String = str(scenario.get("trace_x_key", "t_ms"))
		var xu: String = str(scenario.get("trace_x_unit", "ms"))
		var sample := _hil_panel.get_interpolated_sample() if _hil_panel != null else {}
		if sample.has(xk):
			_hil_scrub_label.text = "Cursor: %.2f %s (%d%%) · %d / %d" % [
				float(sample[xk]), xu, int(round(progress * 100.0)), eff_idx + 1, htot
			]
		else:
			_hil_scrub_label.text = "Waveform Cursor: %d%% (Scenario %d / %d)" % [
				int(round(progress * 100.0)), eff_idx + 1, htot
			]
	var sid: String = str(scenario.get("scenario_id", "HIL"))
	var mid: String = str(scenario.get("machine_id", "")).to_upper()
	_inspector_title.text = "%s · %s (%s / %s)" % [
		sid,
		mid,
		str(scenario.get("fmea_ref", "")),
		str(scenario.get("ctp_ref", "")),
	]
	var lines: Array[String] = [
		str(scenario.get("title", "")),
		str(scenario.get("fault_injected", "")),
		str(scenario.get("expected_safe_behavior", "")),
	]
	var metrics: Dictionary = scenario.get("measured_sim_metrics", {})
	if not metrics.is_empty():
		if metrics.has("shutter_travel_ms"):
			lines.append("Teal blades show assumed travel. The blue strip indicates power only.")
		lines.append("Simulated results · Hardware unmeasured")
		for k in metrics.keys():
			lines.append(" • %s = %s" % [str(k).replace("_", " "), str(metrics[k])])
	var hl: Array = scenario.get("highlight_parts", [])
	if not hl.is_empty():
		lines.append("3D Highlighted Parts: " + ", ".join(hl))
	lines.append("Status: simulation_only=true · hardware_status: unmeasured")
	_inspector_body.text = "\n".join(lines)


func update_state(
	machine_data: Dictionary,
	fit_info: Dictionary,
	ctrl: CycleControllerScript,
	showroom: bool,
	test_rig_on: bool = false,
	rig_layout: String = "standalone",
	build_guide_on: bool = false,
	print_kit_on: bool = false,
	bg_stage_idx: int = 0,
	bg_stage_total: int = 0,
	hil_console_on: bool = false,
	hil_scenario: Dictionary = {},
	print_kit_count: int = 20,
	louver_deg: float = 10.0,
) -> void:
	var code: String = str(machine_data.get("code", "D01"))
	var tier: String = str(machine_data.get("home_fit_tier", "Tier A"))
	if hil_console_on:
		_title_label.text = "Safety HIL Console — %s [%s] (%s)" % [
			str(hil_scenario.get("scenario_id", "HIL-01")),
			str(hil_scenario.get("machine_id", code)).to_upper(),
			str(hil_scenario.get("ctp_ref", "")),
		]
	elif print_kit_on:
		_title_label.text = "Desktop-FDM %d-Part Printable Kit (D01–D05 · 250×210×210 mm)" % print_kit_count
	elif build_guide_on:
		_title_label.text = "%s Interactive Build Guide — Stage %d of %d" % [code, bg_stage_idx + 1, maxi(bg_stage_total, 1)]
	elif test_rig_on:
		_title_label.text = "CTP bench kit   /   Six fixtures" if rig_layout == "standalone" else (
			"%s   /   CTP-02 opening inspector" % code if _gauge_modes.visible else "%s   /   Empty cradle on deployed deck" % code
		)
	elif showroom:
		_title_label.text = "Showroom — All 6 OpenSCAD Concepts (Active: %s)" % code
	else:
		_title_label.text = str(machine_data.get("display_name", code))

	_tier_badge.visible = not (test_rig_on and rig_layout == "standalone")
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

	if hil_console_on:
		var verdict := "Simulation passed" if hil_scenario.get("passed", false) else "Simulation failed"
		_interlock_banner.text = "%s   ·   %s" % [hil_scenario.get("short_title", ""), verdict]
		_interlock_banner.add_theme_color_override("font_color", Color(0.98, 0.72, 0.24))
	elif print_kit_on:
		_interlock_banner.text = "PRINTABLE KIT MODE: %d Single-Body Desktop-FDM STLs (Z=0)" % print_kit_count
		_interlock_banner.add_theme_color_override("font_color", Color(0.36, 0.96, 0.72))
	elif build_guide_on:
		_interlock_banner.text = "BUILD GUIDE MODE: Cyan=Active · Solid=Done · Ghost=Upcoming"
		_interlock_banner.add_theme_color_override("font_color", Color(0.45, 0.88, 0.98))
	elif test_rig_on:
		_interlock_banner.text = "CTP-06 blocked   ·   Above cradle limit" if _rig_blocked else "Bench preview   ·   Hardware unmeasured"
		_interlock_banner.add_theme_color_override("font_color", Color(1.0, 0.48, 0.38) if _rig_blocked else Color(0.45, 0.88, 0.98))
	elif ctrl.is_waiting():
		_interlock_banner.text = ctrl.interlock_reason
		_interlock_banner.add_theme_color_override("font_color", Color(0.98, 0.72, 0.24))
	elif ctrl.interlock_blocked:
		_interlock_banner.text = "SAFETY HALT: " + ctrl.interlock_reason
		_interlock_banner.add_theme_color_override("font_color", Color(0.99, 0.32, 0.32))
	elif not ctrl.passive_notice.is_empty():
		_interlock_banner.text = ctrl.passive_notice
		_interlock_banner.add_theme_color_override("font_color", Color(0.45, 0.85, 0.98))
	else:
		_interlock_banner.text = "Interlocks: NOMINAL (hardware ratings unmeasured)"
		_interlock_banner.add_theme_color_override("font_color", Color(0.38, 0.90, 0.58))

	_reset_btn.visible = ctrl.reset_needed
	var relays: String = ctrl.relay_summary()

	var is_passive: bool = not bool(machine_data.get("electronics_required", true))
	var pwr_str: String = "0 W (PASSIVE)" if is_passive else "%.0f / %.0f W" % [ctrl.power_draw_w, ctrl.psu_rated_w]
	if test_rig_on:
		_telemetry_label.text = (
			"Phase: IDLE (BENCH RIG PAUSED) | Power: %s\n"
			+ "Dog Sensor: ZERO LIVE DOGS (Ballast Rig)\n"
			+ "Waste Gate: SEALED | Wash/Dry: OFF\n"
			+ "Carbon Fan: %.0f CFM | Odor: %.1f ppm"
		) % [
			pwr_str,
			ctrl.fan_cfm_active,
			ctrl.odor_index_ppm,
		]
	else:
		var louv_line: String = ""
		if str(machine_data.get("machine_id", "")) == "d04":
			var louv_state: String = "FAIL-OPEN STACK" if louver_deg >= 60.0 else "CRACKED"
			louv_line = "\nRooftop LOUV1: %.0f deg (%s)" % [louver_deg, louv_state]
		_telemetry_label.text = (
			"Phase: %s%s | Power: %s\n"
			+ "Dog Sensor: %s | Belt: %.2f m/s\n"
			+ "Waste Gate: %s | Wash/Dry: %s\n"
			+ "Carbon Fan: %.0f CFM | Odor: %.1f ppm%s%s"
		) % [
			ctrl.phase,
			" (AUTO)" if ctrl.auto_cycle else "",
			pwr_str,
			"PRESENT" if ctrl.dog_present else "CLEAR",
			ctrl.belt_speed_mps,
			"OPEN/DUMP" if ctrl.gate_open else "SEALED",
			"ACTIVE" if ctrl.wash_active else "OFF",
			ctrl.fan_cfm_active,
			ctrl.odor_index_ppm,
			louv_line,
			"" if relays.is_empty() else "\n" + relays,
		]
	_odor_bar.value = ctrl.odor_index_ppm
	if _telemetry_graph != null:
		_telemetry_graph.set_series(
			ctrl.odor_history,
			ctrl.power_history,
			ctrl.interlock_history,
			ctrl.psu_rated_w,
			is_passive,
			ctrl.fan_running
		)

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
