extends SceneTree
## Graphical smoke test & showcase screenshot capture script for Godot 4.7.2 (xvfb-run + opengl3).
## Saves 31 showcase screenshots into ../renders/:
## 1. godot_showroom.png        — 6-Machine Interactive Showroom with articulated dogs
## 2. godot_d02_walk.png        — D02 Flagship active walk + articulated dog + cyan airflow + sparklines
## 3. godot_d02_exploded.png    — D02 Exploded + X-Ray cutaway + warm-rinse spray droplets
## 4. godot_d03_large_warning.png — D03 Large dog out-of-envelope red wireframe + rising odor plume & sparkline
## 5. godot_d02_inspector.png   — D02 clicked wash_bar highlighted + Sub-BOM & Hardware-STO Inspector card
## 6. godot_ctp_test_rig.png    — CTP-01..06 Bench Test-Rig seated on D02 (zero live dogs) + fixture inspector
## 7. godot_d02_build_guide.png — D02 Interactive Build Guide (Stage 3/8 active scraper/wash/drawer + ghost guards)
## 8. godot_printable_kit.png   — 20-Part 4x5 Desktop-FDM Printable Kit (D01-D05) + 250x210x210 mm FDM cage
## 9. godot_d03_folded.png      — D03 Fold-Away Stowed (+88 deg upright) + STOW1 Hardware-STO lockout (24 W)
## 10. godot_d03_build_guide.png — D03 Interactive Build Guide (Stage 2/7 hinged fold-deck rails & lift springs)
## 11. godot_d01_build_guide.png — D01 Interactive Build Guide (Stage 3/7 rear sump, rotary drum & drawer)
## 12. godot_hil_console.png    — Live Safety HIL Waveform Console (HIL-10 D03 STOW1 + mid-fold 3D playback)
## 13. godot_d04_build_guide.png — D04 Interactive Build Guide (Stage 5/7 rooftop HEPA+carbon turret & LOUV1)
## 14. godot_d04_hil_louver.png — Live Safety HIL Waveform Console (HIL-16 D04 AC/Fan Loss + LOUV1 open +85 deg)
## 15. godot_d06_hil_shutter.png — D06 curtain trip mid-travel with the hood supply off

## 16. godot_d04_ctp_limit.png — D04 72.0 kg proof target clears upgraded 75.0 kg cradle (+3.0 kg margin)
## 17. godot_d03_ctp_profile.png — D03 front placement with rear pad gap
## 18. godot_d02_ctp_slot.png — D02 central drainage slot with the 4 mm blade outline
## 19. godot_d02_ctp_gap.png — D02 adjacent slat gap at the same blade setting
## 20. godot_d02_gauge_tip.png — 4 mm tip centered on the middle slot
## 21. godot_d02_gauge_row.png — same slot with the blade row centered
## 22. godot_d02_depth_limit.png — selected tip at the slat underside
## 23. godot_d02_depth_frame.png — long blade meets a crossbar
## 24. godot_d02_depth_roller.png — long blade meets the front roller
## 25. godot_d02_guard_post.png — integral rod overlaps guard and post
## 26. godot_d02_guard_flip.png — same opening with the gauge reversed
## 27. godot_d02_guard_edge.png — reversed rod beyond the guard end
## 28. godot_d02_ctp_apron.png — D02 remediated front roller apron hood (0.0 mm overlap, 5.50 mm entry gap, +2.08 mm slat-corner clearance blocking Ø12 mm probe)
## 29. godot_d01_ctp_grate.png — D01 stationary rear relief grate (1:1 3D-vs-DXF match, 0.0 mm plenum overlap)
## 30. godot_d05_ctp_fixtures.png — D05 slim 44 mm open-front pedal adapter clearing -Y birch cheek & crank arm
## 31. godot_d03_hil_events.png — HIL-10 D03 residential event jump (Fold halfway · 4.2 s) & step-hold waveform
var _main: Node = null
var _frame: int = 0
var _renders_dir: String = ""


func _init() -> void:
	_renders_dir = ProjectSettings.globalize_path("res://../renders")
	var packed := load("res://scenes/main.tscn") as PackedScene
	if packed == null:
		printerr("FAIL: Could not load res://scenes/main.tscn")
		quit(1)
		return
	_main = packed.instantiate()
	root.add_child(_main)


func _seed_history(steps: int, dt: float) -> void:
	for _i in range(steps):
		_main._cycle.step(dt)


func _process(_dt: float) -> bool:
	_frame += 1
	if _main == null:
		return false

	# Shot 1: 6-Machine Showroom panoramic view
	if _frame == 4:
		_main.set_test_rig_mode(false, "standalone", true)
		_main.set_showroom_mode(true, true)
		_main._cycle.request_phase("WALK")
		_seed_history(12, 0.25)
		_main._sync_hud()
	elif _frame == 9:
		_save_shot("godot_showroom.png")

	# Shot 2: D02 Home Flagship active walk + articulated dog + live sparkline
	elif _frame == 11:
		_main.set_showroom_mode(false, true)
		_main.select_machine("d02", true)
		_main.set_dog_size("medium_22kg")
		_main.set_exploded(0.0)
		_main.set_cutaway(false)
		_main._cycle.set_auto_cycle(false)
		_main._cycle.request_phase("WALK")
		_seed_history(20, 0.25)
		_main._sync_hud()
	elif _frame == 17:
		_save_shot("godot_d02_walk.png")

	# Shot 3: D02 Exploded + X-Ray Frame Cutaway + Wash & Dry spray droplets
	elif _frame == 19:
		_main.set_exploded(0.75)
		_main.set_cutaway(true)
		_main._cycle.request_phase("WASH_AND_DRY")
		_seed_history(16, 0.25)
		_main._sync_hud()
	elif _frame == 25:
		_save_shot("godot_d02_exploded.png")

	# Shot 4: D02 Clickable Subassembly BOM/STO Inspector (unoccupied wash_bar highlighted + live graphs)
	elif _frame == 27:
		_main.set_exploded(0.14)
		_main.set_cutaway(true)
		_main._cycle.request_phase("WASH_AND_DRY")
		_seed_history(10, 0.25)
		_main.select_inspected_part("wash_bar")
		_main._sync_hud()
	elif _frame == 33:
		_save_shot("godot_d02_inspector.png")

	# Shot 5: D03 Large (38 kg) OUT_OF_ENVELOPE red wireframe + odor fan fault + rising sparkline
	elif _frame == 35:
		_main.select_inspected_part("")
		_main.set_exploded(0.0)
		_main.set_cutaway(false)
		_main.select_machine("d03", true)
		_main.set_dog_size("large_38kg")
		_main._cycle.set_fault("odor_fan_off", true)
		_main._cycle.request_phase("POTTY_PAUSE")
		_seed_history(26, 0.25)
		_main._sync_hud()
	elif _frame == 42:
		_save_shot("godot_d03_large_warning.png")

	# Shot 6: CTP-01..06 Bench Test-Rig Mode seated on D02 deck + fixture inspector
	elif _frame == 44:
		_main._cycle.set_fault("odor_fan_off", false)
		_main.set_exploded(0.0)
		_main.set_cutaway(false)
		_main.set_test_rig_mode(true, "d02_overlay", true)
		_main.select_inspected_fixture("occupancy_dummy_ballast_cradle")
		_main._sync_hud()
	elif _frame == 50:
		_save_shot("godot_ctp_test_rig.png")

	# Shot 7: D02 Interactive Build Guide Stage 3/8 (active scraper/wash/drawer highlighted over solid frame+belt & ghosted guards)
	elif _frame == 52:
		_main.set_test_rig_mode(false, "standalone", true)
		_main.select_machine("d02", true)
		_main.set_build_guide_mode(true, true)
		_main.step_build_guide_stage(1)
		_main.step_build_guide_stage(1)
		_main._sync_hud()
	elif _frame == 58:
		_save_shot("godot_d02_build_guide.png")

	# Shot 8: 20-Part 4x5 Desktop-FDM Printable Kit (D01-D05) + 250x210x210 mm wireframe cage + selected D04 LOUV1 hinge
	elif _frame == 60:
		_main.set_build_guide_mode(false, true)
		_main.set_print_kit_mode(true, true)
		_main.select_inspected_printable("d04_louver_fail_open_hinge_bracket")
		_main._sync_hud()
	elif _frame == 66:
		_save_shot("godot_printable_kit.png")

	# Shot 9: D03 Fold-Away Stowed (+88 deg upright) + live STOW1 Hardware-STO banner & 24 W odor-only power
	elif _frame == 68:
		_main.set_print_kit_mode(false, true)
		_main.select_machine("d03", true)
		_main.set_dog_size("medium_22kg")
		_main._cycle.set_auto_cycle(false)
		_main._cycle.request_phase("WASH_AND_DRY")
		_seed_history(12, 0.25)
		_main.set_deck_folded(true, true)
		_seed_history(10, 0.25)
		_main._sync_hud()
	elif _frame == 74:
		_save_shot("godot_d03_folded.png")

	# Shot 10: D03 Interactive Build Guide Stage 2/7 (hinged 726 mm fold-deck rails, Ø12 mm pivot & twin lift springs)
	elif _frame == 76:
		_main.set_deck_folded(false, true)
		_main.set_build_guide_mode(true, true)
		_main.step_build_guide_stage(1)
		_main._sync_hud()
	elif _frame == 82:
		_save_shot("godot_d03_build_guide.png")

	# Shot 11: D01 Interactive Build Guide Stage 3/7 (rear sump funnel, rotary odor drum, rinse bar & drawer)
	elif _frame == 84:
		_main.select_machine("d01", true)
		_main.step_build_guide_stage(1)
		_main.step_build_guide_stage(1)
		_main._sync_hud()
	elif _frame == 90:
		_save_shot("godot_d01_build_guide.png")

	# Shot 12: Live Safety HIL Waveform Console (HIL-10 D03 STOW1 + STRUT1 mid-fold synced 3D playback)
	elif _frame == 92:
		_main.set_build_guide_mode(false, true)
		_main.set_hil_console_mode(true, 9, true)
		_main.set_hil_progress(0.55)
		_main._sync_hud()
	elif _frame == 98:
		_save_shot("godot_hil_console.png")

	# Shot 13: D04 Interactive Build Guide Stage 5/7 (rooftop dual-stage HEPA+carbon turret, Ø204 mm impeller & LOUV1)
	elif _frame == 100:
		_main.set_hil_console_mode(false, 0, true)
		_main.select_machine("d04", true)
		_main.set_build_guide_mode(true, true)
		for _st in range(4):
			_main.step_build_guide_stage(1)
		_main._sync_hud()
	elif _frame == 106:
		_save_shot("godot_d04_build_guide.png")

	# Shot 14: Live Safety HIL Console HIL-16 (D04 AC/Fan loss -> rooftop LOUV1 fail-open +85 deg + stack CO2 < 250 ppm)
	elif _frame == 108:
		_main.set_build_guide_mode(false, true)
		_main.set_hil_console_mode(true, 15, true)
		_main.set_hil_progress(0.55)
		_main._sync_hud()
	elif _frame == 114:
		_save_shot("godot_d04_hil_louver.png")

	# Shot 15: D06 curtain trip. At 94 ms the hood supply is off and UV_SH is halfway closed.
	elif _frame == 116:
		_main.select_hil_scenario(21, true)
		_main.set_hil_progress(0.47)
		_main._sync_hud()
	elif _frame == 122:
		_save_shot("godot_d06_hil_shutter.png")
	elif _frame == 124:
		_main.set_hil_console_mode(false, -1, true)
		_main.set_test_rig_mode(true, "d04_overlay", true)
	elif _frame == 130:
		_save_shot("godot_d04_ctp_limit.png")
	elif _frame == 132:
		_main.set_test_rig_mode(true, "d03_overlay", true)
		_main._hud._rig_pose_buttons["front"].pressed.emit()
		_main._hud._rig_protocol_buttons[2].pressed.emit()
	elif _frame == 138:
		_save_shot("godot_d03_ctp_profile.png")
	elif _frame == 140:
		_main.set_test_rig_mode(true, "d02_overlay", true)
		_main._hud._rig_protocol_buttons[1].pressed.emit()
	elif _frame == 146:
		_save_shot("godot_d02_ctp_slot.png")
		_main._hud._opening_kinds["gaps"].pressed.emit()
	elif _frame == 152:
		_save_shot("godot_d02_ctp_gap.png")
		_main._hud._opening_kinds["slots"].pressed.emit()
		_main._hud._gauge_buttons["tip"].pressed.emit()
		_main._reset_camera(true)
	elif _frame == 158:
		_save_shot("godot_d02_gauge_tip.png")
		_main._hud._gauge_buttons["row"].pressed.emit()
		_main._reset_camera(true)
	elif _frame == 164:
		_save_shot("godot_d02_gauge_row.png")
		_main._hud._depth_button.pressed.emit()
		_main._reset_camera(true)
	elif _frame == 170:
		_save_shot("godot_d02_depth_limit.png")
		_main._hud._opening_map.picked.emit(4)
		_main._reset_camera(true)
	elif _frame == 176:
		_save_shot("godot_d02_depth_frame.png")
		_main._hud._opening_map.picked.emit(85)
		_main._reset_camera(true)
	elif _frame == 182:
		_save_shot("godot_d02_depth_roller.png")
		_main._hud._guard_button.pressed.emit()
		_main._hud._gauge_buttons["tip"].pressed.emit()
		_main._hud._blade_buttons[0].pressed.emit()
		_main._hud._opening_map.picked.emit(26)
		_main._reset_camera(true)
	elif _frame == 188:
		_save_shot("godot_d02_guard_post.png")
		_main._hud._flip_button.pressed.emit()
		_main._reset_camera(true)
	elif _frame == 194:
		_save_shot("godot_d02_guard_flip.png")
		_main._hud._opening_map.picked.emit(84)
		_main._reset_camera(true)
	elif _frame == 200:
		_save_shot("godot_d02_guard_edge.png")
		# Shot 28: Wave 19 D02 remediated above-slat front roller apron hood (0.0 mm overlap, +2.08 mm slat-corner clearance)
		_main._hud._rig_zone_buttons["apron"].pressed.emit()
		_main._reset_camera(true)
	elif _frame == 206:
		_save_shot("godot_d02_ctp_apron.png")
		# Shot 29: Wave 19 D01 stationary rear relief grate (1:1 3D-vs-DXF match, 0.0 mm plenum overlap)
		_main.set_test_rig_mode(true, "d01_overlay", true)
		_main._hud._rig_protocol_buttons[1].pressed.emit()
		_main._hud._rig_zone_buttons["grate"].pressed.emit()
		_main._reset_camera(true)
	elif _frame == 212:
		_save_shot("godot_d01_ctp_grate.png")
		# Shot 30: Wave 19 D05 slim open-front pedal_abuse_load_adapter clearing -Y birch cheek & crank arm
		_main.set_test_rig_mode(true, "d05_overlay", true)
		_main._hud._rig_fixture_buttons["pedal_abuse_load_adapter"].pressed.emit()
		_main._reset_camera(true)
	elif _frame == 218:
		_save_shot("godot_d05_ctp_fixtures.png")
		# Shot 31: Wave 18 residential HIL-10 (D03) event-jump parity ("Fold halfway · 4.2 s") + step-hold waveform
		_main.set_test_rig_mode(false, "standalone", true)
		_main.set_hil_console_mode(true, 9, true)
		_main._hud._hil_events[9].get_node("Fold halfway").pressed.emit()
		_main._sync_hud()
	elif _frame == 224:
		_save_shot("godot_d03_hil_events.png")
		print("GODOT CAPTURE VIEWS PASS: saved 31 showcase screenshots.")
		quit(0)

	return false


func _save_shot(filename: String) -> void:
	var img := root.get_viewport().get_texture().get_image()
	var out_path := _renders_dir.path_join(filename)
	var err := img.save_png(out_path)
	if err != OK:
		printerr("FAIL: save_png failed for %s (err=%d)" % [out_path, err])
		quit(1)
	else:
		print("Captured %s (%dx%d)" % [filename, img.get_width(), img.get_height()])
