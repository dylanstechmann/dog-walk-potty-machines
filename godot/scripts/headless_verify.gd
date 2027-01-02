extends SceneTree
## Headless automated verification suite for Dog Walk & Potty Machines (Godot 4.7.2).
## Runs on a clean project (no .godot/ import cache) and checks:
## 1. Catalog JSON loads all 6 machines (d01..d06) and 3 dog envelopes.
## 2. GLTFDocument runtime loader opens all 6 OpenSCAD-built .glb models and binds
##    all 8 articulated subassembly nodes per machine.
## 3. CycleController transitions cleanly across Walk -> Potty -> Capture -> Wash -> Purge.
## 4. Safety Interlock (Review Focus #2): occupancy blocks Waste Capture / Wash & Dry;
##    toggling occupancy mid-wash immediately halts wash/scraper motion.
## 5. Paw/tail guard trip and power loss immediately drop belt speed to 0.0 m/s.
## 6. Out-of-envelope check (Review Focus #3): large_38kg on D03 reports fits=false
##    with positive length & weight overflow.

const REQUIRED_PARTS := [
	"frame",
	"belt",
	"potty_gate",
	"waste_drawer",
	"wash_bar",
	"odor_fan",
	"safety_guard",
	"dog_proxy",
]

var _failures: Array[String] = []


func _assert_true(cond: bool, msg: String) -> void:
	if not cond:
		_failures.append("FAIL: " + msg)
		printerr("FAIL: " + msg)


func _init() -> void:
	var loader_script = load("res://scripts/catalog_loader.gd")
	var rig_script = load("res://scripts/machine_rig.gd")
	var cycle_script = load("res://scripts/cycle_controller.gd")
	if loader_script == null or rig_script == null or cycle_script == null:
		printerr("FAIL: Core GDScript modules not yet implemented.")
		quit(1)
		return

	var catalog: Dictionary = loader_script.load_catalog()
	_assert_true(catalog.has("machines"), "catalog has machines list")
	_assert_true(catalog.has("dog_envelopes"), "catalog has dog_envelopes")
	var machines: Array = catalog.get("machines", [])
	_assert_true(machines.size() == 6, "expected 6 machines, got %d" % machines.size())

	var status_b: Dictionary = catalog.get("status_boundary", {})
	_assert_true(status_b.get("simulation_only", false) == true, "simulation_only must be true")
	_assert_true(
		status_b.get("veterinary_or_animal_tested", true) == false,
		"veterinary_or_animal_tested must be false"
	)

	var by_id: Dictionary = {}
	for m in machines:
		var mid: String = str(m.get("machine_id", ""))
		by_id[mid] = m
		var rig = rig_script.new()
		var ok: bool = rig.load_machine(m, catalog["dog_envelopes"])
		_assert_true(ok, "GLTFDocument failed loading %s" % mid)
		for part_name in REQUIRED_PARTS:
			_assert_true(
				rig.has_part(part_name),
				"%s missing articulated subassembly node '%s'" % [mid, part_name]
			)
		rig.set_dog_size("large_38kg")
		if mid == "d03":
			_assert_true(
				not rig.current_dog_fits(),
				"D03 must report out_of_envelope for large_38kg (Review Focus #3)"
			)
			var fit_info: Dictionary = rig.current_dog_fit_info()
			_assert_true(
				float(fit_info.get("length_overflow_mm", 0.0)) > 0.0,
				"D03 large_38kg length_overflow_mm must be > 0"
			)
			_assert_true(
				float(fit_info.get("weight_overflow_kg", 0.0)) > 0.0,
				"D03 large_38kg weight_overflow_kg must be > 0"
			)
		else:
			_assert_true(rig.current_dog_fits(), "%s should fit large_38kg" % mid)
		rig.free()

	# Test CycleController + Safety Interlocks on D02 flagship
	var ctrl = cycle_script.new()
	ctrl.configure_machine(by_id["d02"])

	# Walk phase starts cleanly when dog is present
	ctrl.request_phase("WALK")
	ctrl.step(0.5)
	_assert_true(ctrl.phase == "WALK", "WALK phase active")
	_assert_true(ctrl.belt_speed_mps > 0.2, "belt should move during WALK")
	_assert_true(ctrl.dog_present, "dog_present true during WALK")

	# Paw/tail guard trip immediately stops belt
	ctrl.set_fault("paw_guard_tripped", true)
	ctrl.step(0.1)
	_assert_true(ctrl.belt_speed_mps == 0.0, "paw guard trip must zero belt speed")
	_assert_true(ctrl.phase == "FAULT_STOP", "paw guard trip enters FAULT_STOP")
	ctrl.set_fault("paw_guard_tripped", false)
	_assert_true(ctrl.phase == "FAULT_STOP" and ctrl.reset_needed, "releasing the guard must leave D02 stopped until RST1")
	ctrl.press_reset()

	# Power loss immediately stops belt and must NOT flip dog_present when unoccupied
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.1)
	_assert_true(not ctrl.dog_present, "WASH_AND_DRY should start unoccupied")
	ctrl.set_fault("power_loss", true)
	ctrl.step(0.1)
	_assert_true(ctrl.belt_speed_mps == 0.0, "power loss must zero belt speed")
	_assert_true(
		not ctrl.dog_present,
		"unoccupied power_loss must NOT flip dog_present to true"
	)
	ctrl.set_fault("power_loss", false)
	_assert_true(ctrl.phase == "FAULT_STOP" and ctrl.reset_needed, "returning mains must leave D02 stopped until RST1")
	ctrl.press_reset()

	# Review Focus #2: Occupancy interlock MUST block BOTH WASTE_CAPTURE and WASH_AND_DRY
	ctrl.set_fault("occupancy_override", true)
	ctrl.request_phase("WASTE_CAPTURE")
	ctrl.step(0.2)
	_assert_true(ctrl.interlock_blocked, "occupancy_override must block WASTE_CAPTURE")
	_assert_true(not ctrl.gate_open, "gate_open must stay false when occupied")
	_assert_true(not ctrl.scraper_active, "scraper_active must stay false when occupied")
	_assert_true(ctrl.belt_speed_mps == 0.0, "belt_speed_mps must be 0 when capture blocked")

	# Mid-WASTE_CAPTURE occupancy must immediately halt gate/scraper AND freeze rig motion
	var d02_rig = rig_script.new()
	d02_rig.load_machine(by_id["d02"], catalog["dog_envelopes"])
	ctrl.set_fault("occupancy_override", false)
	ctrl.request_phase("WASTE_CAPTURE")
	ctrl.step(0.75)
	_assert_true(ctrl.restart_held and not ctrl.gate_open, "gate must stay shut until the deck has been clear for 1 s")
	ctrl.step(0.25)
	d02_rig.apply_cycle_state(ctrl, 0.25)
	_assert_true(ctrl.gate_open, "gate_open true during unoccupied WASTE_CAPTURE")
	var gate_before_halt: float = d02_rig._gate_angle
	ctrl.set_fault("occupancy_override", true)
	ctrl.step(0.1)
	d02_rig.apply_cycle_state(ctrl, 0.25)
	_assert_true(ctrl.interlock_blocked, "mid-capture occupancy triggers interlock")
	_assert_true(not ctrl.gate_open, "mid-capture occupancy stops gate drive")
	_assert_true(
		is_equal_approx(d02_rig._gate_angle, gate_before_halt),
		"gate animation must freeze in place while interlock_blocked"
	)
	d02_rig.free()

	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.2)
	_assert_true(ctrl.interlock_blocked, "occupancy_override must set interlock_blocked=true")
	_assert_true(not ctrl.wash_active, "wash_active must stay false when occupied")
	_assert_true(not ctrl.scraper_active, "scraper_active must stay false when occupied")
	_assert_true(ctrl.belt_speed_mps == 0.0, "belt_speed_mps must be 0 when wash blocked")

	# Clearing occupancy allows WASH_AND_DRY; re-triggering occupancy mid-wash halts immediately
	ctrl.set_fault("occupancy_override", false)
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.75)
	_assert_true(ctrl.restart_held and not ctrl.wash_active, "wash must stay off until the deck has been clear for 1 s")
	ctrl.step(0.25)
	_assert_true(not ctrl.interlock_blocked, "wash allowed when unoccupied")
	_assert_true(ctrl.wash_active, "wash_active true during unoccupied WASH_AND_DRY")
	ctrl.set_fault("occupancy_override", true)
	ctrl.step(0.1)
	_assert_true(ctrl.interlock_blocked, "mid-wash occupancy immediately triggers interlock")
	_assert_true(not ctrl.wash_active, "mid-wash occupancy immediately stops wash")
	_assert_true(not ctrl.scraper_active, "mid-wash occupancy immediately stops scraper")
	ctrl.set_fault("occupancy_override", false)
	_verify_restart_hold(ctrl, by_id)
	_verify_walk_key(ctrl, by_id)
	_verify_tunnel_reset(ctrl, by_id)
	_verify_relay_sequences(ctrl, by_id)

	# Odor fan fault causes odor ppm to rise during POTTY_PAUSE and fan purge reduces it
	ctrl.request_phase("POTTY_PAUSE")
	ctrl.set_fault("odor_fan_off", true)
	var ppm_start: float = ctrl.odor_index_ppm
	for _i in range(20):
		ctrl.step(0.1)
	var ppm_faulted: float = ctrl.odor_index_ppm
	_assert_true(ppm_faulted > ppm_start + 1.0, "odor ppm must rise when fan faulted")

	ctrl.set_fault("odor_fan_off", false)
	ctrl.request_phase("ODOR_PURGE")
	for _i in range(30):
		ctrl.step(0.1)
	_assert_true(ctrl.odor_index_ppm < ppm_faulted, "carbon fan purge must lower odor ppm")

	# Review Focus #4 (Wave 2): D05 zero-electronics passive unit MUST stay running under power_loss
	ctrl.configure_machine(by_id["d05"])
	ctrl.request_phase("WALK")
	ctrl.step(0.2)
	ctrl.set_fault("power_loss", true)
	ctrl.step(0.2)
	_assert_true(
		ctrl.phase == "WALK",
		"D05 0W passive unit must stay in WALK under mains power_loss, got '%s'" % ctrl.phase
	)
	_assert_true(
		ctrl.belt_speed_mps > 0.2,
		"D05 dog-powered slat belt must remain active during power_loss"
	)
	_assert_true(
		not ctrl.interlock_blocked,
		"D05 0W passive unit must not enter electrical interlock halt on power_loss"
	)
	_assert_true(
		ctrl.passive_notice.contains("0 W PASSIVE"),
		"D05 power_loss must populate passive_notice, got '%s'" % ctrl.passive_notice
	)
	# Verify passive D05 ODOR_PURGE lowers odor_index_ppm via passive charcoal decay (0 CFM)
	ctrl.request_phase("POTTY_PAUSE")
	for _i in range(20):
		ctrl.step(0.1)
	var d05_ppm_peak: float = ctrl.odor_index_ppm
	ctrl.request_phase("ODOR_PURGE")
	for _i in range(30):
		ctrl.step(0.1)
	_assert_true(
		ctrl.odor_index_ppm < d05_ppm_peak - 0.5,
		"D05 passive ODOR_PURGE must lower odor ppm (peak=%.2f now=%.2f)" % [d05_ppm_peak, ctrl.odor_index_ppm]
	)
	ctrl.set_fault("power_loss", false)

	# Review Focus #4 (Wave 2): D03 wall-cabinet fan must explode outward (+X), not through wall
	var d03_rig = rig_script.new()
	d03_rig.load_machine(by_id["d03"], catalog["dog_envelopes"])
	var fan_base_x: float = d03_rig._parts["odor_fan"].position.x
	d03_rig.set_exploded(1.0)
	var fan_exp_x: float = d03_rig._parts["odor_fan"].position.x
	_assert_true(
		fan_exp_x > fan_base_x + 0.05,
		"D03 odor_fan must explode outward (+X): base=%.3f exploded=%.3f" % [fan_base_x, fan_exp_x]
	)
	d03_rig.free()

	# Wave 4 Step 2: Live power budget, rolling telemetry history, DogAnimator & FluidVisualizer
	ctrl.configure_machine(by_id["d02"])
	ctrl.request_phase("WASH_AND_DRY")
	for _i in range(6):
		ctrl.step(0.25)
	_assert_true(is_equal_approx(ctrl.power_draw_w, 255.0), "D02 must rinse on 255 W of its 288 W, got %.1f" % ctrl.power_draw_w)
	_assert_true(ctrl.wash_active and not ctrl.scraper_active, "D02 must not scrape while it rinses")
	_assert_true(is_equal_approx(ctrl.belt_speed_mps, 0.45), "D02 must rinse its belt at 0.45 m/s, got %.2f" % ctrl.belt_speed_mps)
	ctrl.request_phase("WASTE_CAPTURE")
	ctrl.step(1.0)
	_assert_true(is_equal_approx(ctrl.power_draw_w, 161.0), "D02 must scrape on 161 W, got %.1f" % ctrl.power_draw_w)
	_assert_true(ctrl.scraper_active and not ctrl.wash_active, "D02 must not rinse while it scrapes")
	_assert_true(is_equal_approx(ctrl.belt_speed_mps, 0.45), "D02 must scrape its belt at 0.45 m/s, got %.2f" % ctrl.belt_speed_mps)
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(1.0)
	var d02_wash_w: float = ctrl.power_draw_w
	ctrl.set_fault("occupancy_override", true)
	ctrl.step(0.25)
	_assert_true(
		ctrl.power_draw_w < d02_wash_w - 100.0,
		"D02 STO interlock must cut wash/heater wattage immediately (was %.1f now %.1f)" % [d02_wash_w, ctrl.power_draw_w]
	)
	ctrl.set_fault("occupancy_override", false)
	_assert_true(ctrl.odor_history.size() >= 4, "CycleController must record rolling odor_history")
	_assert_true(ctrl.power_history.size() >= 4, "CycleController must record rolling power_history")

	# D02 walks on 6 W standby, 28 W fan, 30 W for its brake at any speed, and up to 139.2 W for the belt.
	for walk_mps: float in [0.6, 1.8]:
		ctrl.configure_machine(by_id["d02"])
		ctrl.set_target_walk_speed(walk_mps)
		ctrl.request_phase("WALK")
		ctrl.step(0.25)
		_assert_true(is_equal_approx(ctrl.belt_speed_mps, walk_mps), "D02 must walk at %.1f m/s, got %.2f" % [walk_mps, ctrl.belt_speed_mps])
		_assert_true(
			absf(ctrl.power_draw_w - (64.0 + 139.2 * walk_mps / 1.8)) < 0.01,
			"D02 at %.1f m/s should draw %.1f W, got %.1f" % [walk_mps, 64.0 + 139.2 * walk_mps / 1.8, ctrl.power_draw_w]
		)

	# D06 walks on 18 W standby, 96 W fan, 36 W for its 16 N*m SPR_BRK brake at any speed, and up to 360 W for CONV_M.
	for walk_mps: float in [1.1, 2.2]:
		ctrl.configure_machine(by_id["d06"])
		ctrl.set_target_walk_speed(walk_mps)
		ctrl.request_phase("WALK")
		ctrl.step(0.25)
		_assert_true(is_equal_approx(ctrl.belt_speed_mps, walk_mps), "D06 must walk at %.1f m/s, got %.2f" % [walk_mps, ctrl.belt_speed_mps])
		_assert_true(
			absf(ctrl.power_draw_w - (150.0 + 360.0 * walk_mps / 2.2)) < 0.01,
			"D06 at %.1f m/s should draw %.1f W, got %.1f" % [walk_mps, 150.0 + 360.0 * walk_mps / 2.2, ctrl.power_draw_w]
		)
	# D06 wash & macerator power (standby 18 W + fan 96 W + waste_capture 372 W = 486 W; wash_and_dry 372 W = 486 W)
	ctrl.configure_machine(by_id["d06"])
	ctrl.request_phase("WASTE_CAPTURE")
	ctrl.step(0.25)
	_assert_true(ctrl.interlock_reason.contains("10 s to wash"), "D06 clear-deck reset banner must mention 10 s wash wait, got: %s" % ctrl.interlock_reason)
	ctrl.press_reset()
	ctrl.request_phase("WASTE_CAPTURE")
	ctrl.step(0.25)
	_assert_true(is_equal_approx(ctrl.power_draw_w, 486.0), "D06 WASTE_CAPTURE must draw 486 W (18+96+372), got %.1f" % ctrl.power_draw_w)
	_assert_true(is_equal_approx(ctrl.belt_speed_mps, 0.45), "D06 WASTE_CAPTURE must run conveyor at 0.45 m/s, got %.2f" % ctrl.belt_speed_mps)
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.25)
	_assert_true(is_equal_approx(ctrl.power_draw_w, 486.0), "D06 WASH_AND_DRY must draw 486 W (18+96+372), got %.1f" % ctrl.power_draw_w)
	_assert_true(ctrl.wash_active and not ctrl.scraper_active, "D06 must not run macerator and UV-C/rinse concurrently")
	ctrl.set_fault("occupancy_override", true)
	ctrl.step(0.25)
	_assert_true(ctrl.power_draw_w < 200.0, "D06 STO interlock must cut wash wattage immediately, got %.1f" % ctrl.power_draw_w)
	ctrl.set_fault("occupancy_override", false)

	ctrl.configure_machine(by_id["d05"])
	ctrl.request_phase("WALK")
	ctrl.step(0.5)
	_assert_true(is_equal_approx(ctrl.power_draw_w, 0.0), "D05 0 W unit must report 0.0 W on WALK")
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.5)
	_assert_true(is_equal_approx(ctrl.power_draw_w, 0.0), "D05 0 W unit must report 0.0 W on WASH_AND_DRY")

	var dog_script = load("res://scripts/dog_animator.gd")
	_assert_true(dog_script != null, "res://scripts/dog_animator.gd must exist")
	if dog_script != null:
		var dog = dog_script.new()
		root.add_child(dog)
		dog.configure_envelope(catalog["dog_envelopes"]["medium_22kg"])
		ctrl.configure_machine(by_id["d02"])
		ctrl.request_phase("WALK")
		ctrl.step(0.3)
		dog.apply_state(ctrl, 0.3, 0.08, -0.12, 0.26)
		_assert_true(dog.gait_phase > 0.1, "DogAnimator gait_phase must advance during WALK")
		_assert_true(dog.squat_amount < 0.15, "DogAnimator must stand tall during WALK")
		ctrl.request_phase("POTTY_PAUSE")
		for _i in range(12):
			ctrl.step(0.1)
			dog.apply_state(ctrl, 0.1, 0.08, -0.12, 0.26)
		_assert_true(dog.squat_amount > 0.5, "DogAnimator must enter rear-squat posture on POTTY_PAUSE")
		# Review fix #4: rear paws must stay grounded on deck (Y >= -0.005 m) across all dog sizes
		for sz_key in ["small_8kg", "medium_22kg", "large_38kg"]:
			dog.configure_envelope(catalog["dog_envelopes"][sz_key])
			for _k in range(20):
				dog.apply_state(ctrl, 0.1, 0.08, -0.12, 0.26)
			var min_paw_y: float = dog.get_min_paw_local_y()
			_assert_true(
				min_paw_y >= -0.005,
				"DogAnimator %s squat paw Y must stay >= -0.005 m (no deck clipping), got %.4f" % [sz_key, min_paw_y]
			)
		dog.queue_free()

	var fluid_script = load("res://scripts/fluid_visualizer.gd")
	_assert_true(fluid_script != null, "res://scripts/fluid_visualizer.gd must exist")
	if fluid_script != null:
		var fv = fluid_script.new()
		root.add_child(fv)
		ctrl.configure_machine(by_id["d02"])
		ctrl.request_phase("WASH_AND_DRY")
		ctrl.step(0.5)
		fv.update_fluids(ctrl, 0.2, Vector3(0.12, 0.14, 0.0), Vector3(-0.22, 0.26, 0.0), true)
		_assert_true(fv.active_wash_count == 0, "FluidVisualizer must not spray during the restart hold")
		ctrl.step(0.5)
		fv.update_fluids(ctrl, 0.2, Vector3(0.12, 0.14, 0.0), Vector3(-0.22, 0.26, 0.0), true)
		_assert_true(fv.active_wash_count > 0, "FluidVisualizer must emit rinse spray during WASH_AND_DRY")
		# Wave 5 Task 4 minor cleanup: set_fluids_visible(false) immediately zeros active counts
		fv.set_fluids_visible(false)
		_assert_true(fv.active_wash_count == 0, "set_fluids_visible(false) must immediately zero active_wash_count")
		fv.set_fluids_visible(true)
		fv.update_fluids(ctrl, 0.1, Vector3(0.12, 0.14, 0.0), Vector3(-0.22, 0.26, 0.0), true)
		_assert_true(fv.active_wash_count > 0, "FluidVisualizer resumes spray when re-enabled")
		ctrl.set_fault("occupancy_override", true)
		ctrl.step(0.1)
		fv.update_fluids(ctrl, 0.1, Vector3(0.12, 0.14, 0.0), Vector3(-0.22, 0.26, 0.0), true)
		_assert_true(fv.active_wash_count == 0, "FluidVisualizer must zero spray immediately on STO interlock")
		ctrl.set_fault("occupancy_override", false)
		fv.queue_free()

	# Wave 4 Step 3: CTP-01..06 TestRigViewer + MachineRig DogAnimator & part ray-pick
	var rig_view_script = load("res://scripts/test_rig_viewer.gd")
	_assert_true(rig_view_script != null, "res://scripts/test_rig_viewer.gd must exist")
	if rig_view_script != null:
		var tv = rig_view_script.new()
		root.add_child(tv)
		var loaded_rig: bool = tv.load_rig(catalog.get("ctp_test_rig", {}))
		_assert_true(loaded_rig, "TestRigViewer must load ctp_test_rig.glb")
		_assert_true(tv.get_fixture_count() == 6, "TestRigViewer must bind all 6 CTP fixtures")
		tv.set_layout_mode("d02_overlay")
		var cradle_y_d02: float = tv.get_fixture_world_y("occupancy_dummy_ballast_cradle")
		_assert_true(
			absf(cradle_y_d02 - 0.26) < 0.02,
			"d02_overlay ballast cradle must seat on D02 deck Y=0.26 m, got %.3f" % cradle_y_d02
		)
		tv.set_layout_mode("d05_overlay")
		var cradle_y_d05: float = tv.get_fixture_world_y("occupancy_dummy_ballast_cradle")
		_assert_true(
			absf(cradle_y_d05 - 0.21) < 0.02,
			"d05_overlay ballast cradle must seat on D05 deck Y=0.21 m, got %.3f" % cradle_y_d05
		)
		tv.set_layout_mode("standalone")
		var hit_fix: String = tv.pick_fixture_by_ray(Vector3(-0.11, 2.0, 0.0), Vector3(0.0, -1.0, 0.0))
		_assert_true(
			hit_fix == "occupancy_dummy_ballast_cradle",
			"standalone ray-pick expected occupancy_dummy_ballast_cradle, got '%s'" % hit_fix
		)
		tv.queue_free()

	var pick_rig = rig_script.new()
	root.add_child(pick_rig)
	pick_rig.load_machine(by_id["d02"], catalog["dog_envelopes"])
	pick_rig.set_exploded(0.0)
	_assert_true(pick_rig.is_animated_dog_active(), "DogAnimator must be active when exploded < 0.20")
	pick_rig.set_exploded(0.5)
	_assert_true(not pick_rig.is_animated_dog_active(), "OpenSCAD dog_proxy takes over when exploded >= 0.20")
	pick_rig.set_exploded(0.0)
	var wash_box: AABB = pick_rig.get_part_aabb_world("wash_bar")
	var wash_hit: String = pick_rig.pick_part_by_ray(
		wash_box.get_center() + Vector3(0.0, 0.0, 2.0),
		Vector3(0.0, 0.0, -1.0)
	)
	_assert_true(wash_hit == "wash_bar", "MachineRig part ray-pick expected 'wash_bar', got '%s'" % wash_hit)
	# Review fix #2: ray aimed through hollow U-shaped safety_guard onto dog must select dog_proxy, not safety_guard
	var dog_box: AABB = pick_rig.get_part_aabb_world("dog_proxy")
	var cam_eye := dog_box.get_center() + Vector3(1.1, 0.55, 1.35)
	var dog_hit: String = pick_rig.pick_part_by_ray(cam_eye, (dog_box.get_center() - cam_eye).normalized())
	_assert_true(dog_hit == "dog_proxy", "Ray through hollow safety_guard onto dog expected 'dog_proxy', got '%s'" % dog_hit)
	# Review fix #3: selecting dog_proxy when articulated DogAnimator is active must highlight DogAnimator
	pick_rig.set_selected_part("dog_proxy")
	_assert_true(pick_rig._dog_anim.is_highlighted, "Selecting dog_proxy must highlight active DogAnimator")
	pick_rig.set_selected_part("wash_bar")
	_assert_true(not pick_rig._dog_anim.is_highlighted, "Selecting wash_bar must clear DogAnimator highlight")
	_assert_true(pick_rig.selected_part_name == "wash_bar", "set_selected_part tracks selection")
	pick_rig.set_selected_part("")

	# Wave 7A: MachineRig Build Guide progressive stage highlighting & clean exit restoration
	_assert_true(
		pick_rig.has_method("set_build_guide_stage"),
		"MachineRig must implement set_build_guide_stage()"
	)
	if pick_rig.has_method("set_build_guide_stage"):
		var wash_base_y: float = pick_rig._base_pos["wash_bar"].y
		pick_rig.set_build_guide_stage(
			true,
			["potty_gate", "wash_bar", "waste_drawer"],
			["frame", "belt"]
		)
		_assert_true(
			not pick_rig.is_animated_dog_active(),
			"Build Guide mode must hide animated dog"
		)
		_assert_true(
			pick_rig._parts["wash_bar"].position.y > wash_base_y + 0.025,
			"Build Guide active part wash_bar must lift >= 0.025 m"
		)
		var guard_mis: Array = pick_rig._collect_mesh_instances(pick_rig._parts["safety_guard"])
		_assert_true(not guard_mis.is_empty(), "safety_guard has MeshInstance3D")
		if not guard_mis.is_empty():
			var gmat = guard_mis[0].get_surface_override_material(0)
			_assert_true(
				gmat is StandardMaterial3D and (gmat as StandardMaterial3D).albedo_color.a < 0.30,
				"Build Guide upcoming safety_guard must render translucent blueprint ghost (alpha < 0.30)"
			)
		pick_rig.set_build_guide_stage(false, [], [])
		_assert_true(
			is_equal_approx(pick_rig._parts["wash_bar"].position.y, wash_base_y),
			"Exiting Build Guide must restore wash_bar Y transform cleanly"
		)
		_assert_true(
			pick_rig.is_animated_dog_active(),
			"Exiting Build Guide must restore animated dog visibility"
		)
		if not guard_mis.is_empty():
			var orig_gmat = guard_mis[0].get_surface_override_material(0)
			_assert_true(
				orig_gmat is StandardMaterial3D and (orig_gmat as StandardMaterial3D).albedo_color.a > 0.30,
				"Exiting Build Guide must restore safety_guard original material (no orphaned ghost)"
			)

	pick_rig.queue_free()

	# Wave 10A: PrintableKitViewer (20-part 4x5 printable_stls_kit.glb + 250x210x210 mm FDM cage)
	var pkit_script = load("res://scripts/printable_kit_viewer.gd")
	_assert_true(pkit_script != null, "res://scripts/printable_kit_viewer.gd must exist")
	if pkit_script != null:
		var pv = pkit_script.new()
		root.add_child(pv)
		var loaded_pkit: bool = pv.load_kit(catalog.get("printable_kit", {}))
		_assert_true(loaded_pkit, "PrintableKitViewer must load printable_stls_kit.glb")
		_assert_true(pv.get_part_count() == 20, "PrintableKitViewer must bind all 20 desktop-FDM parts, got %d" % pv.get_part_count())
		_assert_true(pv.has_build_volume_cage(), "PrintableKitViewer must render 250x210x210 mm FDM cage")
		var latch_box: AABB = pv.get_part_aabb_world("d05_weight_interlock_latch_14mm")
		_assert_true(
			absf(latch_box.position.y) < 0.005,
			"d05_weight_interlock_latch_14mm must sit on Y=0 build plate, got %.4f" % latch_box.position.y
		)
		var hit_part: String = pv.pick_part_by_ray(
			Vector3(-0.3375, 2.0, -0.450),
			Vector3(0.0, -1.0, 0.0)
		)
		_assert_true(
			hit_part == "d05_weight_interlock_latch_14mm",
			"PrintableKitViewer ray-pick expected d05_weight_interlock_latch_14mm, got '%s'" % hit_part
		)
		var hit_d04: String = pv.pick_part_by_ray(
			Vector3(-0.1125, 2.0, -0.225),
			Vector3(0.0, -1.0, 0.0)
		)
		_assert_true(
			hit_d04 == "d04_louver_fail_open_hinge_bracket",
			"PrintableKitViewer D04 ray-pick expected d04_louver_fail_open_hinge_bracket, got '%s'" % hit_d04
		)
		var hit_d03: String = pv.pick_part_by_ray(
			Vector3(-0.1125, 2.0, 0.0),
			Vector3(0.0, -1.0, 0.0)
		)
		_assert_true(
			hit_d03 == "d03_stow_interlock_cam_bracket",
			"PrintableKitViewer D03 ray-pick expected d03_stow_interlock_cam_bracket, got '%s'" % hit_d03
		)
		var hit_d01: String = pv.pick_part_by_ray(
			Vector3(-0.1125, 2.0, 0.450),
			Vector3(0.0, -1.0, 0.0)
		)
		_assert_true(
			hit_d01 == "d01_tether_breakaway_clip_15n",
			"PrintableKitViewer D01 ray-pick expected d01_tether_breakaway_clip_15n, got '%s'" % hit_d01
		)
		pv.set_selected_part("d04_louver_fail_open_hinge_bracket")
		_assert_true(
			pv.selected_part_name == "d04_louver_fail_open_hinge_bracket",
			"PrintableKitViewer set_selected_part tracks selected D04 part"
		)
		pv.queue_free()

	# HILConsolePanel native _draw() oscilloscope & edge clamping
	var hil_script = load("res://scripts/hil_console_panel.gd")
	_assert_true(hil_script != null, "res://scripts/hil_console_panel.gd must exist")
	if hil_script != null:
		var hp = hil_script.new()
		root.add_child(hp)
		var shil: Dictionary = catalog.get("safety_hil", {})
		var scs: Array = shil.get("scenarios", [])
		_assert_true(scs.size() == 36, "catalog safety_hil must provide 36 scenarios, got %d" % scs.size())
		for sc in scs:
			hp.set_scenario(sc, 0.5)
			_assert_true(hp.progress >= 0.0 and hp.progress <= 1.0, "HILConsolePanel progress in [0,1]")
		# Review Focus #4: out-of-range progress clamping & 0/1-sample traces must never error
		if not scs.is_empty():
			hp.set_scenario(scs[0], -0.5)
			_assert_true(is_equal_approx(hp.progress, 0.0), "Negative progress clamps to 0.0")
			if scs.size() > 15:
				hp.set_scenario(scs[15], 1.5)
				_assert_true(is_equal_approx(hp.progress, 1.0), "Progress > 1.0 clamps to 1.0")
		var empty_sc := {"scenario_id": "EMPTY", "trace_x_key": "t_ms", "trace_x_unit": "ms", "trace_channels": [], "trace_samples": []}
		hp.set_scenario(empty_sc, 0.5)
		var one_sc := {"scenario_id": "ONE", "trace_x_key": "t_s", "trace_x_unit": "s", "trace_channels": [{"key": "v", "label": "V", "unit": "V", "min_val": 0.0, "max_val": 24.0}], "trace_samples": [{"t_s": 0.0, "v": 12.0}]}
		hp.set_scenario(one_sc, 0.5)
		_assert_true(hp.redraw_count >= scs.size() + 2, "HILConsolePanel triggered deterministic redraws across all scenarios")
		# Wave 20: exact float progress comparison must trigger redraw even when 4-decimal rounding collides
		if scs.size() > 3:
			hp.set_scenario(scs[3], 0.7192)
			var rc_before: int = hp.redraw_count
			hp.set_scenario(scs[3], 0.7192308)
			_assert_true(hp.redraw_count == rc_before + 1, "HILConsolePanel redraws on sub-1e-4 progress changes (got %d vs %d)" % [hp.redraw_count, rc_before + 1])
		hp.queue_free()

	ctrl.free()

	# Verify main.tscn boots cleanly, HUD reports splash deficit on D03+large_38kg,
	# and Showroom ray-pick resolves clicked machine IDs
	var packed := load("res://scenes/main.tscn") as PackedScene
	_assert_true(packed != null, "res://scenes/main.tscn loads cleanly")
	if packed != null:
		_main_node = packed.instantiate()
		root.add_child(_main_node)
		# Defer assertions to frame 1 after _ready() has finished on main_node
		return

	_finish()


var _main_node: Node = null
var _checked_main: bool = false


func _process(_dt: float) -> bool:
	if _main_node == null or _checked_main:
		return false
	_checked_main = true
	_main_node.select_machine("d03", true)
	_main_node.set_dog_size("large_38kg")
	var fit_txt: String = _main_node._hud._fit_banner.text
	_assert_true(fit_txt.contains("OUT OF ENVELOPE"), "HUD displays OUT OF ENVELOPE for D03 large")
	_assert_true(fit_txt.contains("splash"), "HUD displays splash height deficit for D03 large")
	_main_node.set_showroom_mode(true, true)
	var picked: String = _main_node.pick_showroom_machine_by_ray(
		Vector3(0.0, 5.0, -1.25),
		Vector3(0.0, -1.0, 0.0)
	)
	_assert_true(picked == "d02", "Showroom ray-pick expected 'd02', got '%s'" % picked)

	# Wave 4 Step 4: Live main.tscn BOM/STO part inspector, TelemetryGraph & CTP Test-Rig mode
	_main_node.set_showroom_mode(false, true)
	_main_node.select_machine("d02", true)
	_assert_true(_main_node._hud._telemetry_graph != null, "HUD must include TelemetryGraph widget")
	_main_node.select_inspected_part("wash_bar")
	var insp_txt: String = _main_node._hud._inspector_body.text
	_assert_true(insp_txt.contains("3.6"), "D02 wash_bar inspector must display reconciled mass 3.6 kg, got: %s" % insp_txt)
	_assert_true(insp_txt.contains("KSAFE1"), "D02 wash_bar inspector must display STO cutoff KSAFE1")
	_assert_true(insp_txt.contains("40 C"), "D02 wash_bar inspector must display 40 C thermal cutoff")

	# Review fix #5: switching to Showroom clears 3D highlights on both MachineRig and TestRigViewer
	_main_node.set_showroom_mode(true, true)
	_assert_true(
		_main_node._rigs["d02"].selected_part_name == "",
		"set_showroom_mode(true) must clear 3D MachineRig selection highlight"
	)

	# Review fix #1: Test-Rig "Zero Live Dogs" mode must clear/pause live cycle and gate dog/cycle/fault controls
	_main_node.set_showroom_mode(false, true)
	_main_node.select_machine("d02", true)
	_main_node._cycle.request_phase("POTTY_PAUSE")
	_assert_true(_main_node._cycle.dog_present, "Precondition: POTTY_PAUSE has dog_present=true")
	_main_node.set_test_rig_mode(true, "d02_overlay", true)
	_assert_true(_main_node.test_rig_mode, "Test-Rig mode must be active")
	_main_node._process(0.5)
	_assert_true(_main_node._cycle.phase == "IDLE", "Test-Rig mode must reset cycle phase to IDLE, got %s" % _main_node._cycle.phase)
	_assert_true(not _main_node._cycle.dog_present, "Test-Rig Zero Live Dogs mode must have dog_present=false")
	_assert_true(_main_node._hud._dog_buttons["large_38kg"].disabled, "Test-Rig mode must disable dog-size buttons")
	_assert_true(_main_node._hud._phase_buttons["WALK"].disabled, "Test-Rig mode must disable cycle-phase buttons")
	_assert_true(_main_node._hud._fault_checks["occupancy_override"].disabled, "Test-Rig mode must disable safety fault checks")
	_main_node.select_inspected_fixture("occupancy_dummy_ballast_cradle")
	var rig_txt: String = _main_node._hud._inspector_body.text
	_assert_true(rig_txt.contains("CTP-01"), "CTP fixture inspector must list CTP-01")
	_assert_true(rig_txt.contains("75.0"), "CTP fixture inspector must note upgraded 75.0 kg ballast capacity")
	_main_node.set_showroom_mode(true, true)
	_assert_true(
		_main_node._test_rig.selected_fixture_name == "",
		"set_showroom_mode(true) must clear 3D TestRigViewer fixture highlight"
	)
	_main_node.set_showroom_mode(false, true)
	_main_node.set_test_rig_mode(false, "standalone", true)

	# Wave 5 Task 4: _switch_to_single_machine preserves test_rig_layout & clears fixture highlight
	_main_node.set_test_rig_mode(true, "d02_overlay", true)
	_main_node.select_inspected_fixture("occupancy_dummy_ballast_cradle")
	_main_node._switch_to_single_machine("d05")
	_assert_true(not _main_node.test_rig_mode, "_switch_to_single_machine exits test_rig_mode")
	_assert_true(_main_node.active_machine_id == "d05", "_switch_to_single_machine selects d05")
	_assert_true(_main_node.test_rig_layout == "d02_overlay", "_switch_to_single_machine preserves remembered test_rig_layout")
	_assert_true(_main_node._test_rig.selected_fixture_name == "", "_switch_to_single_machine clears fixture highlight")

	# TelemetryGraph handles 0/1/120 samples & preserves real <100 W PSU rating
	var tg = _main_node._hud._telemetry_graph
	var empty_f: Array[float] = []
	var empty_b: Array[bool] = []
	tg.set_series(empty_f, empty_f, empty_b, 50.0, false, true)
	_assert_true(is_equal_approx(tg.psu_max_w, 50.0), "TelemetryGraph must preserve true PSU rating 50 W (not clamp to 100 W), got %.1f" % tg.psu_max_w)
	var one_f: Array[float] = [4.0]
	var one_b: Array[bool] = [true]
	tg.set_series(one_f, one_f, one_b, 288.0, false, true)
	var full_o: Array[float] = []
	var full_p: Array[float] = []
	var full_i: Array[bool] = []
	for k in range(120):
		full_o.append(float(k) * 0.25)
		full_p.append(120.0)
		full_i.append(k == 0 or k == 119)
	tg.set_series(full_o, full_p, full_i, 288.0, false, true)
	_assert_true(tg.odor_samples.size() == 120, "TelemetryGraph retains 120-sample rolling series")
	# Important #7: shifting an interior STO band while n==120 & tail holds steady must trigger redraw
	var steady_o: Array[float] = []
	var steady_p: Array[float] = []
	var steady_i: Array[bool] = []
	for k in range(120):
		steady_o.append(1.2)
		steady_p.append(34.0)
		steady_i.append(k == 10)
	tg.set_series(steady_o, steady_p, steady_i, 288.0, false, true)
	var before_rc: int = tg.redraw_count
	steady_i[10] = false
	steady_i[9] = true
	tg.set_series(steady_o, steady_p, steady_i, 288.0, false, true)
	_assert_true(
		tg.redraw_count > before_rc,
		"TelemetryGraph must redraw when interior STO band scrolls at steady tail (n==120)"
	)

	# Wave 7A: MainSimulator Build Guide (B) & Print Kit (P) mode exclusivity & state restoration
	_assert_true(
		_main_node.has_method("set_build_guide_mode"),
		"MainSimulator must implement set_build_guide_mode()"
	)
	_assert_true(
		_main_node.has_method("set_print_kit_mode"),
		"MainSimulator must implement set_print_kit_mode()"
	)
	if _main_node.has_method("set_build_guide_mode") and _main_node.has_method("set_print_kit_mode"):
		_main_node._switch_to_single_machine("d02", true)
		_main_node._cycle.set_auto_cycle(true)
		_main_node._cycle.request_phase("WALK")
		_main_node.set_build_guide_mode(true, true)
		_assert_true(_main_node.build_guide_mode, "Build Guide mode active on D02")
		_assert_true(not _main_node.showroom_mode and not _main_node.test_rig_mode and not _main_node.print_kit_mode, "Build Guide mutually exclusive with other modes")
		_assert_true(_main_node._cycle.phase == "IDLE", "Build Guide pauses wash cycle to IDLE")
		_assert_true(_main_node.build_guide_stage_index == 0, "Build Guide starts at stage 1 (index 0)")
		_main_node.step_build_guide_stage(1)
		_main_node.step_build_guide_stage(1)
		_assert_true(_main_node.build_guide_stage_index == 2, "Build Guide stepped to Stage 3 (index 2)")
		var bg_txt: String = _main_node._hud._inspector_body.text
		_assert_true(bg_txt.contains("STG-D02-03"), "Build Guide HUD displays STG-D02-03, got: %s" % bg_txt)
		_assert_true(bg_txt.contains("FJ-D02-04"), "Build Guide HUD displays synced fastener FJ-D02-04")
		_assert_true(bg_txt.contains("d02_wash_nozzle_manifold_block"), "Build Guide HUD displays printable STL")

		# Wave 9A: Switch to D01 in Build Guide mode -> 7 stages, synced to FJ-D01-01 & 3-decimal <0.1 mm tolerance (Minor #2)
		_main_node.select_machine("d01", true)
		_assert_true(_main_node.build_guide_mode, "Switching to D01 keeps Build Guide mode active")
		_assert_true(_main_node.build_guide_stage_index == 0, "Switching to D01 resets stage index to 0")
		var d01_bg_txt: String = _main_node._hud._inspector_body.text
		_assert_true(d01_bg_txt.contains("STG-D01-01"), "D01 Build Guide shows STG-D01-01, got: %s" % d01_bg_txt)
		_assert_true(d01_bg_txt.contains("FJ-D01-01"), "D01 Build Guide displays synced fastener FJ-D01-01")
		_main_node.step_build_guide_stage(1)
		_assert_true(
			_main_node._hud._inspector_body.text.contains("0.018 mm"),
			"Minor #2: Build Guide formats <0.1 mm H7 fit to 3 decimals (0.018 mm), got: %s" % _main_node._hud._inspector_body.text
		)

		# Wave 8A: Switch to D03 in Build Guide mode -> 7 stages, synced to FJ-D03-01 & d03_french_cleat_wall_bar
		_main_node.select_machine("d03", true)
		_assert_true(_main_node.build_guide_mode, "Switching D02 -> D03 keeps Build Guide mode active")
		_assert_true(_main_node.build_guide_stage_index == 0, "Switching to D03 resets stage index to 0")
		var d03_bg_txt: String = _main_node._hud._inspector_body.text
		_assert_true(d03_bg_txt.contains("STG-D03-01"), "D03 Build Guide shows STG-D03-01, got: %s" % d03_bg_txt)
		_assert_true(d03_bg_txt.contains("FJ-D03-01"), "D03 Build Guide displays synced wall-stud fastener FJ-D03-01")
		for _s in range(10):
			_main_node.step_build_guide_stage(1)
		_assert_true(_main_node.build_guide_stage_index == 6, "D03 Build Guide clamps cleanly at Stage 7 (index 6)")

		# Wave 10A: Switch to D04 in Build Guide mode -> 7 stages (5/5 residential guides), FJ-D04-01 & LOUV1
		_main_node.select_machine("d04", true)
		_assert_true(_main_node.build_guide_mode, "Switching to D04 keeps Build Guide mode active")
		_assert_true(_main_node.build_guide_stage_index == 0, "Switching to D04 resets stage index to 0")
		var d04_bg_txt: String = _main_node._hud._inspector_body.text
		_assert_true(d04_bg_txt.contains("STG-D04-01"), "D04 Build Guide shows STG-D04-01, got: %s" % d04_bg_txt)
		_assert_true(d04_bg_txt.contains("FJ-D04-01"), "D04 Build Guide displays synced fastener FJ-D04-01")
		for _s in range(10):
			_main_node.step_build_guide_stage(1)
		_assert_true(_main_node.build_guide_stage_index == 6, "D04 Build Guide clamps cleanly at Stage 7 (index 6)")

		# Switch to D05 in Build Guide mode -> 7 stages, starts at Stage 1
		_main_node.select_machine("d05", true)
		_assert_true(_main_node.build_guide_mode, "Switching D04 -> D05 keeps Build Guide mode active")
		_assert_true(_main_node.build_guide_stage_index == 0, "Switching to D05 resets stage index to 0")
		_assert_true(_main_node._hud._inspector_body.text.contains("STG-D05-01"), "D05 Build Guide shows STG-D05-01")
		for _s in range(10):
			_main_node.step_build_guide_stage(1)
		_assert_true(_main_node.build_guide_stage_index == 6, "D05 Build Guide clamps cleanly at Stage 7 (index 6)")

		# Wave 33: Click D06 Build Guide button directly -> 6 commercial stages (all 6/6 machines)
		_assert_true(_main_node._hud._bg_machine_buttons.has("d06"), "Build Guide stepper must include dynamic D06 button")
		(_main_node._hud._bg_machine_buttons["d06"] as Button).pressed.emit()
		_assert_true(_main_node.active_machine_id == "d06", "Clicking D06 Build Guide button activates d06")
		_assert_true(_main_node.build_guide_mode, "Clicking D06 Build Guide button keeps Build Guide mode active")
		_assert_true(_main_node.build_guide_stage_index == 0, "Switching to D06 resets stage index to 0")
		var d06_bg_txt: String = _main_node._hud._inspector_body.text
		_assert_true(d06_bg_txt.contains("STG-D06-01"), "D06 Build Guide shows STG-D06-01")
		_assert_true(d06_bg_txt.contains("commercial concept"), "D06 Build Guide displays commercial concept copy instead of wiring/check stage")
		_assert_true(d06_bg_txt.contains("QUALIFIED COMMERCIAL ELECTRICIAN"), "D06 Build Guide surfaces mains_safety_warning")
		for _s in range(10):
			_main_node.step_build_guide_stage(1)
		_assert_true(_main_node.build_guide_stage_index == 5, "D06 Build Guide clamps cleanly at Stage 6 (index 5)")
		# Direct entry into Build Guide from single-machine D06
		_main_node._switch_to_single_machine("d06", true)
		_main_node.set_build_guide_mode(true, true)
		_assert_true(_main_node.build_guide_mode and _main_node.active_machine_id == "d06" and _main_node.build_guide_stage_index == 0, "Direct Build Guide entry from D06 lands on Stage 1")

		# Transition directly Build Guide -> Print Kit (P)
		_main_node.set_print_kit_mode(true, true)
		_assert_true(_main_node.print_kit_mode, "Print Kit mode active")
		_assert_true(not _main_node.build_guide_mode, "Print Kit cleanly exits Build Guide mode")
		_assert_true(_main_node._printable_kit.visible, "PrintableKitViewer visible in Print Kit mode")
		_assert_true(not _main_node._rigs["d06"].visible and not _main_node._rigs["d05"].visible, "Machine rigs (including D06) hidden in Print Kit mode")
		_assert_true(_main_node._hud._title_label.text.contains("20-Part"), "Wave 10A: Print Kit title interpolates 20-Part, got: %s" % _main_node._hud._title_label.text)
		_assert_true(_main_node._hud._interlock_banner.text.contains("20 Single-Body"), "Wave 10A: Print Kit banner interpolates 20 parts")
		# Wave 9A Minor #6: KEY_X must NOT toggle cutaway_enabled while in Print Kit mode
		var cutaway_before_x: bool = _main_node.cutaway_enabled
		var x_ev := InputEventKey.new()
		x_ev.keycode = KEY_X
		x_ev.pressed = true
		_main_node._unhandled_key_input(x_ev)
		_assert_true(_main_node.cutaway_enabled == cutaway_before_x, "Wave 9A Minor #6: KEY_X must be blocked in Print Kit mode")
		_main_node.select_inspected_printable("d05_weight_interlock_latch_14mm")
		var pk_txt: String = _main_node._hud._inspector_body.text
		_assert_true(pk_txt.contains("d05_weight_interlock_latch_14mm"), "Print Kit HUD displays selected part name")
		_assert_true(pk_txt.contains("100%"), "Print Kit HUD displays 100% infill")
		_assert_true(pk_txt.contains("+4.0 mm"), "Print Kit HUD displays +4.0 mm FDM-vs-CNC latch clevis note")

		# Transition Print Kit -> Single D02 restores rig cleanly (no ghost materials, dog active & stays visible!)
		_main_node._switch_to_single_machine("d02", true)
		_assert_true(not _main_node.print_kit_mode and not _main_node.build_guide_mode, "Returned to Single Machine mode cleanly")
		_assert_true(not _main_node._printable_kit.visible, "PrintableKitViewer hidden on exit")
		_assert_true(_main_node._rigs["d02"].visible, "D02 rig visible again")
		_assert_true(_main_node._rigs["d02"].is_animated_dog_active(), "D02 animated dog restored cleanly")
		# Critical #1 regression test: step _process() >= 1.2 s after exiting static modes and prove dog stays visible & auto_cycle restored
		for _step_i in range(12):
			_main_node._process(0.1)
		_assert_true(_main_node._cycle.dog_present, "Critical #1: exiting Print Kit -> Single must restore _cycle.dog_present=true")
		_assert_true(_main_node._cycle.auto_cycle, "Critical #1: exiting Print Kit -> Single must restore _cycle.auto_cycle=true")
		_assert_true(_main_node._rigs["d02"]._dog_anim.visible, "Critical #1: DogAnimator must remain visible after 1.2 s post-exit")

		# Direct toggle exits: Build Guide -> off, Esc exits Build Guide, chained Build Guide -> Print Kit -> off, and Test Rig -> off
		_main_node.set_build_guide_mode(true, true)
		_assert_true(_main_node._hud._envelope_btn.disabled, "Wave 7A Minor #7: Build Guide disables Dog Clearance toggle")
		_assert_true(_main_node._hud._airflow_btn.disabled, "Wave 7A Minor #7: Build Guide disables Airflow toggle")
		_assert_true(not _main_node._hud._fit_banner.visible, "Wave 7A Minor #7: Build Guide hides stale Envelope Fit banner")
		_assert_true(not _main_node._hud._cutaway_btn.disabled, "Build Guide keeps X-Ray Cutaway usable")
		var esc_ev := InputEventKey.new()
		esc_ev.keycode = KEY_ESCAPE
		esc_ev.pressed = true
		_main_node._unhandled_key_input(esc_ev)
		_assert_true(not _main_node.build_guide_mode, "Wave 7A Minor #8: Esc exits Build Guide cleanly")
		for _step_i in range(12):
			_main_node._process(0.1)
		_assert_true(_main_node._cycle.dog_present and _main_node._rigs["d02"]._dog_anim.visible, "Critical #1: exiting Build Guide via Esc restores visible dog")

		_main_node.set_build_guide_mode(true, true)
		_main_node.set_print_kit_mode(true, true)
		_assert_true(_main_node._hud._cutaway_btn.disabled, "Wave 7A Minor #7: Print Kit disables X-Ray toggle")
		_assert_true(_main_node._hud._envelope_btn.disabled, "Wave 7A Minor #7: Print Kit disables Dog Clearance toggle")
		_assert_true(_main_node._hud._airflow_btn.disabled, "Wave 7A Minor #7: Print Kit disables Airflow toggle")
		_assert_true(not _main_node._hud._fit_banner.visible, "Wave 7A Minor #7: Print Kit hides stale Envelope Fit banner")
		_main_node.set_print_kit_mode(false, true)
		for _step_i in range(12):
			_main_node._process(0.1)
		_assert_true(_main_node._cycle.dog_present and _main_node._rigs["d02"]._dog_anim.visible, "Critical #1: chained Build Guide -> Print Kit -> off restores visible dog")

		_main_node.set_test_rig_mode(true, "d02_overlay", true)
		_main_node.set_test_rig_mode(false, "standalone", true)
		for _step_i in range(12):
			_main_node._process(0.1)
		_assert_true(_main_node._cycle.dog_present and _main_node._rigs["d02"]._dog_anim.visible, "Critical #1: toggling Test Rig off restores visible dog")

		# Wave 8A: D03 interactive Fold / Stow Deck (Key F) + STOW1 Hardware-STO interlock
		_assert_true(_main_node.has_method("set_deck_folded"), "MainSimulator must implement set_deck_folded()")
		if _main_node.has_method("set_deck_folded"):
			_main_node._switch_to_single_machine("d02", true)
			_assert_true(_main_node._hud._fold_deck_btn.disabled, "Fold/Stow button must be disabled on non-foldable D02")
			_main_node._switch_to_single_machine("d03", true)
			_main_node.set_dog_size("medium_22kg")
			_assert_true(not _main_node._hud._fold_deck_btn.disabled, "Fold/Stow button must be enabled on foldable D03")
			_main_node._cycle.request_phase("WASH_AND_DRY")
			_main_node._process(0.5)
			var banner: Label = _main_node._hud._interlock_banner
			_assert_true(banner.text.begins_with("RESTART HOLD"), "HUD must name the restart hold, got '%s'" % banner.text)
			_main_node._process(0.5)
			_assert_true(_main_node._cycle.wash_active, "Precondition: D03 unoccupied WASH_AND_DRY active before folding")
			_assert_true(banner.text.begins_with("Interlocks: NOMINAL"), "HUD must clear the restart hold, got '%s'" % banner.text)
			_main_node.set_deck_folded(true, true)
			_main_node._process(0.1)
			_assert_true(_main_node.deck_folded, "D03 deck_folded active")
			_assert_true(_main_node._cycle.interlock_blocked, "STOW1 fold interlock must set interlock_blocked=true")
			_assert_true(_main_node._cycle.interlock_reason.contains("STOW1"), "STOW1 reason displayed in HUD/cycle")
			_assert_true(not _main_node._cycle.wash_active and not _main_node._cycle.gate_open, "STOW1 must cut MIST_V & GATE_M immediately")
			_assert_true(_main_node._cycle.power_draw_w <= 25.0, "STOW1 must drop actuators to 0 W (standby+fan <= 25 W), got %.1f" % _main_node._cycle.power_draw_w)
			_assert_true(not _main_node._rigs["d03"].is_animated_dog_active(), "Folded D03 must hide animated dog")
			_assert_true(
				absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) > 1.35,
				"Folded D03 belt must rotate ~88 deg upright (rad > 1.35), got %.3f" % _main_node._rigs["d03"]._parts["belt"].rotation.z
			)
			# Review Focus #1 & Minor #2: exploded slider must stay locked at 0.0 while D03 deck_folded is active
			_assert_true(not _main_node._hud._explode_slider.editable, "Minor #2: explode slider disabled when D03 deck_folded")
			_main_node.set_exploded(0.6)
			_assert_true(is_equal_approx(_main_node.exploded_amount, 0.0), "Review Focus #1: set_exploded blocked while deck_folded")
			_main_node.set_deck_folded(false, true)
			_main_node._cycle.request_phase("WALK")
			for _k in range(6):
				_main_node._process(0.1)
			_assert_true(not _main_node.deck_folded, "Unfolding clears deck_folded")
			_assert_true(not _main_node._cycle.interlock_blocked, "Unfolding clears STOW1 interlock")
			_assert_true(absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) < 0.05, "Unfolded D03 belt returns flat")
			_assert_true(_main_node._rigs["d03"]._dog_anim.visible, "Unfolded D03 restores visible dog on WALK")

		# Wave 9A: Live Safety HIL Waveform Console (Key H) + HIL-10 3D D03 fold sync (Review Focus #1)
		_assert_true(_main_node.has_method("set_hil_console_mode"), "MainSimulator must implement set_hil_console_mode()")
		if _main_node.has_method("set_hil_console_mode"):
			_main_node._switch_to_single_machine("d02", true)
			_main_node._cycle.set_auto_cycle(true)
			_main_node._cycle.request_phase("WALK")
			# Enter HIL Console on HIL-10 (index 9: D03 STOW1 + full 88 deg damped fold)
			_main_node.set_hil_console_mode(true, 9, true)
			_assert_true(_main_node.hil_console_mode, "HIL Console mode active")
			_assert_true(_main_node.active_machine_id == "d03", "HIL-10 switches 3D stage to D03")
			_main_node.set_hil_progress(0.0)
			_assert_true(absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) < 0.05, "HIL-10 t=0 keeps D03 deck flat")
			_main_node.set_hil_progress(1.0)
			_assert_true(
				absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) > 1.35,
				"Review Focus #1: HIL-10 progress=1.0 drives D03 belt to +88 deg, got %.3f" % _main_node._rigs["d03"]._parts["belt"].rotation.z
			)
			# Important #9 (NaN guard): NaN/INF progress must clamp safely to 0.0 (never propagate NaN)
			_main_node._hud._hil_panel.set_scenario(_main_node._active_hil_scenario(), NAN)
			_assert_true(not is_nan(_main_node._hud._hil_panel.progress) and is_equal_approx(_main_node._hud._hil_panel.progress, 0.0), "HILConsolePanel must reject NaN progress")
			# Important #7b: continuous playback frames must NOT churn rig materials across all 6 rigs
			_main_node.set_hil_progress(0.1)
			var refresh_before: int = int(_main_node.get("hil_material_refresh_count")) if _main_node.get("hil_material_refresh_count") != null else -1
			_assert_true(refresh_before > 0, "MainSimulator must track hil_material_refresh_count")
			_main_node.set_hil_playing(true)
			for _play_i in range(5):
				_main_node._process(0.1)
			var refresh_after: int = int(_main_node.get("hil_material_refresh_count")) if _main_node.get("hil_material_refresh_count") != null else -1
			_assert_true(refresh_after == refresh_before, "Important #7: HIL playback must not churn rig materials per frame (%d -> %d)" % [refresh_before, refresh_after])
			_main_node.set_hil_playing(false)
			# Switch to HIL-13 (index 12: D01 AC loss spring-return rotary drum 90->0 deg)
			_main_node.select_hil_scenario(12, true)
			_assert_true(_main_node.active_machine_id == "d01", "HIL-13 switches 3D stage to D01")
			_main_node.set_hil_progress(0.0)
			_assert_true(absf(_main_node._rigs["d01"]._parts["potty_gate"].rotation.z) > 1.2, "HIL-13 t=0 shows rotary drum open ~90 deg")
			_main_node.set_hil_progress(1.0)
			_assert_true(absf(_main_node._rigs["d01"]._parts["potty_gate"].rotation.z) < 0.05, "HIL-13 t=100% snaps drum sealed to 0 deg")
			# Wave 10A Review Focus #4: Switch to HIL-16 (index 15: D04 AC & 80 CFM loss -> LOUV1 fail-open 10->85 deg)
			_main_node.select_hil_scenario(15, true)
			_assert_true(_main_node.active_machine_id == "d04", "HIL-16 switches 3D stage to D04")
			_assert_true(_main_node._rigs["d04"].has_method("get_louver_angle_deg"), "D04 MachineRig must expose get_louver_angle_deg()")
			if _main_node._rigs["d04"].has_method("get_louver_angle_deg"):
				_main_node.set_hil_progress(0.0)
				_assert_true(
					float(_main_node._rigs["d04"].get_louver_angle_deg()) <= 11.0,
					"HIL-16 t=0 holds LOUV1 at ~10 deg, got %.2f" % float(_main_node._rigs["d04"].get_louver_angle_deg())
				)
				_main_node.set_hil_progress(1.0)
				_assert_true(
					float(_main_node._rigs["d04"].get_louver_angle_deg()) >= 84.5,
					"Review Focus #4: HIL-16 progress=1.0 drives D04 rooftop LOUV1 to 85 deg, got %.2f" % float(_main_node._rigs["d04"].get_louver_angle_deg())
				)
				# Continuous playback on HIL-16 must cause 0 extra material churn
				_main_node.set_hil_progress(0.05)
				var d04_ref_before: int = int(_main_node.get("hil_material_refresh_count"))
				_main_node.set_hil_playing(true)
				for _p16 in range(5):
					_main_node._process(0.1)
				var d04_ref_after: int = int(_main_node.get("hil_material_refresh_count"))
				_assert_true(d04_ref_after == d04_ref_before, "Review Focus #4: HIL-16 playback causes 0 material churn (%d -> %d)" % [d04_ref_before, d04_ref_after])
				_main_node.set_hil_playing(false)
			# D06 hood supply must switch on a tick while the leaves move continuously.
			var hud = _main_node._hud
			_assert_true(not hud._live_controls.visible, "HIL replaces the live-cycle controls")
			hud._hil_machine_buttons["d06"].pressed.emit()
			_assert_true(_main_node.hil_scenario_index == 17, "D06 picker jumps to HIL-18")
			_assert_true(not hud._hil_case_buttons[15].visible and hud._hil_case_buttons[21].visible, "HIL picker filters by machine")
			hud._hil_case_buttons[21].pressed.emit()
			_assert_true(_main_node.hil_scenario_index == 21, "D06 case picker reaches HIL-22")
			_main_node.set_hil_playing(true)
			hud._hil_events[21].get_node("Relay open").pressed.emit()
			_assert_true(not _main_node.hil_playing and is_equal_approx(_main_node.hil_progress, 0.17), "Pause at relay opening")
			hud._hil_events[21].get_node("Shutter halfway").pressed.emit()
			_assert_true(is_equal_approx(_main_node.hil_progress, 0.47), "Jump to shutter halfway")

			var tunnel = _main_node._rigs["d06"]
			_assert_true(_main_node.active_machine_id == "d06", "HIL-22 selects the commercial tunnel")
			_assert_true(tunnel._d06_shutter.visible and tunnel._d06_leaves.size() == 2, "HIL-22 shows two shutter leaves")
			_assert_true(not tunnel.is_animated_dog_active(), "No dog in the shutter playback")
			var tunnel_refreshes: int = _main_node.hil_material_refresh_count
			for tick in [0.0, 33.5, 34.0, 94.0, 154.0, 200.0, 94.0, 33.5]:
				_main_node.set_hil_progress(tick / 200.0)
				var state: Dictionary = _main_node._hud._hil_panel.get_interpolated_sample()
				var expected_open := clampf((154.0 - tick) / 120.0, 0.0, 1.0)
				var gap := float(tunnel._d06_leaves[1].position.x - tunnel._d06_leaves[0].position.x) - 0.048
				_assert_true(absf(gap - 0.096 * expected_open) < 0.00001, "HIL-22 leaf separation at %s ms" % tick)
				_assert_true(float(state["hood_v"]) == (24.0 if tick < 34.0 else 0.0), "HIL-22 voltage step at %s ms" % tick)
				_assert_true(tunnel._d06_supply_indicator.emission_enabled == (tick < 34.0), "HIL-22 indicator at %s ms" % tick)
			_assert_true(tunnel_refreshes == _main_node.hil_material_refresh_count, "HIL-22 scrubbing reuses materials")
			_main_node.select_hil_scenario(20, true)
			_assert_true(not tunnel._d06_shutter.visible, "HIL-21 hides the shutter overlay")
			_main_node.select_hil_scenario(19, true)
			_main_node.set_hil_progress(0.40)
			_assert_true(tunnel._d06_shutter.visible and not tunnel._d06_supply_indicator.emission_enabled, "HIL-20 mains loss")
			_assert_true(is_equal_approx(tunnel._d06_leaves[1].position.x, 0.048), "HIL-20 halfway closed at 80 ms")

			# Verify ALL 36 HIL scenarios (HIL-01..HIL-36) have valid step_keys,
			# monotonic in-bounds semantic events, event jump buttons, and discrete edge holding.
			_assert_true(_main_node._hil_scenarios.size() == 36, "Expected 36 HIL scenarios, got %d" % _main_node._hil_scenarios.size())
			for sc_i in range(_main_node._hil_scenarios.size()):
				var sc_d: Dictionary = _main_node._hil_scenarios[sc_i]
				var sid_s: String = str(sc_d["scenario_id"])
				_assert_true(sc_d.has("step_keys") and sc_d["step_keys"] is Array, sid_s + " has step_keys array")
				_assert_true(sc_d.has("events") and sc_d["events"] is Dictionary and not (sc_d["events"] as Dictionary).is_empty(), sid_s + " has non-empty semantic events")
				var xk_s: String = str(sc_d["trace_x_key"])
				var samps: Array = sc_d["trace_samples"]
				var t0_v: float = float(samps[0][xk_s])
				var t1_v: float = float(samps[-1][xk_s])
				var prev_ev: float = maxf(t0_v, float(sc_d["fault_onset_x"]))
				var ev_box: VBoxContainer = hud._hil_events[sc_i]
				for ev_name in (sc_d["events"] as Dictionary).keys():
					var ev_t: float = float(sc_d["events"][ev_name])
					_assert_true(ev_t > prev_ev and ev_t < t1_v, "%s event %s in monotonic bounds" % [sid_s, ev_name])
					prev_ev = ev_t
					_assert_true(ev_box.has_node(NodePath(ev_name)), "%s has event button %s" % [sid_s, ev_name])

			# Test residential discrete staircase holding & event jumps directly on D02, D03, D01, D04, D05
			hud._hil_machine_buttons["d02"].pressed.emit()
			_assert_true(_main_node.hil_scenario_index == 0, "D02 picker jumps to HIL-01")
			_main_node.set_hil_progress(32.5 / 80.0)
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["dom_act_v"]) == 24.0, "HIL-01 holds 24 V before 33 ms step")
			_assert_true(hud._hil_scrub_label.text.begins_with("Cursor: "), "HIL scrub label shows timestamp cursor")
			var rc_before: int = hud._hil_panel.redraw_count
			hud._hil_panel.set_scenario(hud._hil_panel.scenario, hud._hil_panel.progress)
			_assert_true(hud._hil_panel.redraw_count == rc_before, "HILConsolePanel deduplicates repeated redraws on unchanged state")
			_main_node.set_hil_playing(true)
			hud._hil_events[0].get_node("STO drop").pressed.emit()
			_assert_true(not _main_node.hil_playing and float(hud._hil_panel.get_interpolated_sample()["dom_act_v"]) == 0.0, "HIL-01 STO drop pauses at 0 V")

			_main_node.select_hil_scenario(3, true) # HIL-04 D02 thermal cutoff
			_main_node.set_hil_progress(5.8085 / 8.0)
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["wash_w"]) == 152.0, "HIL-04 holds 152 W before 5.809 s step")
			hud._hil_events[3].get_node("Thermal cutoff").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["wash_w"]) == 0.0, "HIL-04 Thermal cutoff snaps to 0 W")

			_main_node.select_hil_scenario(5, true) # HIL-06 D02 cross-fault latch
			hud._hil_events[5].get_node("Cross-fault latch").pressed.emit()
			var h06_cf: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h06_cf["cross_fault"]) == 1.0 and float(h06_cf["dom_act_v"]) == 24.0, "HIL-06 Cross-fault latch at 21 ms")
			hud._hil_events[5].get_node("STO drop").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["dom_act_v"]) == 0.0, "HIL-06 STO drop at 33 ms")

			# Verify single-button active highlight (never mutually disabling closely spaced events on HIL-08 / HIL-16)
			_main_node.select_hil_scenario(7, true) # HIL-08 D05 1200 s trace
			for ev_lbl in ["Start", "Drum sealed 0°"]:
				hud._hil_events[7].get_node(ev_lbl).pressed.emit()
				var disabled_cnt := 0
				for ev_d in hud._hil_event_buttons[7]:
					if (ev_d["btn"] as Button).disabled:
						disabled_cnt += 1
				_assert_true(disabled_cnt == 1, "HIL-08 %s disables strictly 1 event button (got %d)" % [ev_lbl, disabled_cnt])

			_main_node.select_hil_scenario(9, true) # HIL-10 D03 fold latch
			hud._hil_events[9].get_node("STOW1 STO drop").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["dom_act_v"]) == 0.0, "HIL-10 STOW1 drops dom_act_v to 0 V at 0.033 s")
			hud._hil_events[9].get_node("Fold halfway").pressed.emit()
			_assert_true(absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) > 0.65 and absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) < 0.90, "HIL-10 Fold halfway tilts D03 deck ~44 deg")
			hud._hil_events[9].get_node("Fold latch 88°").pressed.emit()
			_assert_true(absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) > 1.45, "HIL-10 Fold latch 88° drives D03 deck to 88 deg")

			_main_node.select_hil_scenario(12, true) # HIL-13 D01 drum return
			hud._hil_events[12].get_node("Drum sealed 0°").pressed.emit()
			_assert_true(absf(_main_node._rigs["d01"]._parts["potty_gate"].rotation.z) < 0.05, "HIL-13 Drum sealed 0° snaps D01 drum closed")
			hud._hil_events[12].get_node("Deck stopped").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["deck_mps"]) == 0.0, "HIL-13 Deck stopped at 286 ms")

			_main_node.select_hil_scenario(15, true) # HIL-16 D04 LOUV1 fail-open
			for ev_lbl in ["Start", "Fault injected", "Bus 0 V", "LOUV1 open 85°", "Drum sealed 0°"]:
				hud._hil_events[15].get_node(ev_lbl).pressed.emit()
				var disabled_cnt := 0
				for ev_d in hud._hil_event_buttons[15]:
					if (ev_d["btn"] as Button).disabled:
						disabled_cnt += 1
				_assert_true(disabled_cnt == 1, "HIL-16 %s disables strictly 1 event button (got %d)" % [ev_lbl, disabled_cnt])
			hud._hil_events[15].get_node("LOUV1 halfway").pressed.emit()
			_assert_true(float(_main_node._rigs["d04"].get_louver_angle_deg()) > 45.0 and float(_main_node._rigs["d04"].get_louver_angle_deg()) < 55.0, "HIL-16 LOUV1 halfway at ~50 deg")
			hud._hil_events[15].get_node("LOUV1 open 85°").pressed.emit()
			_assert_true(float(_main_node._rigs["d04"].get_louver_angle_deg()) >= 84.5, "HIL-16 LOUV1 open 85° drives rooftop louver open")

			# Direct checks on ZoneFitDiagram._clip_segment_to_rect & HUDController._humanize_criteria
			var clip_rect := Rect2(10.0, 20.0, 100.0, 80.0)
			var zfd_script = preload("res://scripts/zone_fit_diagram.gd")
			var hud_script = preload("res://scripts/hud_controller.gd")
			var c_in: PackedVector2Array = zfd_script._clip_segment_to_rect(Vector2(20.0, 30.0), Vector2(80.0, 70.0), clip_rect)
			_assert_true(c_in.size() == 2 and c_in[0].is_equal_approx(Vector2(20.0, 30.0)) and c_in[1].is_equal_approx(Vector2(80.0, 70.0)), "Clip preserves interior segment")
			var c_cross: PackedVector2Array = zfd_script._clip_segment_to_rect(Vector2(-10.0, 60.0), Vector2(130.0, 60.0), clip_rect)
			_assert_true(c_cross.size() == 2 and c_cross[0].is_equal_approx(Vector2(10.0, 60.0)) and c_cross[1].is_equal_approx(Vector2(110.0, 60.0)), "Clip trims horizontal crossing segment")
			var c_vert: PackedVector2Array = zfd_script._clip_segment_to_rect(Vector2(60.0, 0.0), Vector2(60.0, 120.0), clip_rect)
			_assert_true(c_vert.size() == 2 and c_vert[0].is_equal_approx(Vector2(60.0, 20.0)) and c_vert[1].is_equal_approx(Vector2(60.0, 100.0)), "Clip trims vertical Y-axis crossing segment")
			var c_diag: PackedVector2Array = zfd_script._clip_segment_to_rect(Vector2(0.0, 0.0), Vector2(120.0, 120.0), clip_rect)
			_assert_true(c_diag.size() == 2 and c_diag[0].is_equal_approx(Vector2(20.0, 20.0)) and c_diag[1].is_equal_approx(Vector2(100.0, 100.0)), "Clip trims diagonal crossing segment on both axes")
			var c_out: PackedVector2Array = zfd_script._clip_segment_to_rect(Vector2(0.0, 0.0), Vector2(5.0, 5.0), clip_rect)
			_assert_true(c_out.is_empty(), "Clip rejects exterior segment")
			var c_deg: PackedVector2Array = zfd_script._clip_segment_to_rect(Vector2(50.0, 50.0), Vector2(50.2, 50.2), clip_rect)
			_assert_true(c_deg.is_empty(), "Clip rejects sub-pixel degenerate segment")
			_assert_true(
				hud_script._humanize_criteria("Cut (WASH_V) on (heavy_gravity_base)") == "Cut (WASH_V) on (heavy gravity base)",
				"HUDController._humanize_criteria preserves uppercase hardware IDs while humanizing snake_case tags"
			)

			_main_node.select_hil_scenario(6, true) # HIL-07 D05 pedal lockout
			hud._hil_events[6].get_node("150 N full load").pressed.emit()
			_assert_true(is_equal_approx(float(hud._hil_panel.get_interpolated_sample()["pedal_n"]), 150.0), "HIL-07 jumps to 150 N full load")
			# Wave 31: verify welded KCMD1 single-fault scenarios HIL-28 (D02 reset), HIL-29 (D02 walk key) & HIL-30 (D06 pull cord)
			_main_node.select_hil_scenario(27, true) # HIL-28
			hud._hil_events[27].get_node("Reset let go").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["dom_act_v"]) == 0.0, "HIL-28 holds DOM-ACT at 0 V at reset with KCMD1 welded")
			_main_node.select_hil_scenario(28, true) # HIL-29
			hud._hil_events[28].get_node("Key back in").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["belt_v"]) == 0.0, "HIL-29 holds belt feed at 0 V when key returns with KCMD1 welded")
			_main_node.select_hil_scenario(29, true) # HIL-30
			hud._hil_events[29].get_node("Reset let go").pressed.emit()
			_assert_true(float(hud._hil_panel.get_interpolated_sample()["conv_v"]) == 0.0, "HIL-30 holds D06 CONV_M at 0 V at reset with KCMD1 welded")
			# Wave 32: verify paired status-wire short (HIL-31) and runtime KCMD1 EDM weld detection (HIL-32 D02, HIL-33 D06)
			_main_node.select_hil_scenario(30, true) # HIL-31
			hud._hil_events[30].get_node("Fault latched (LED1)").pressed.emit()
			var h31_latch: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h31_latch["led1_on"]) == 1.0 and float(h31_latch["wash_w"]) == 0.0, "HIL-31 latches LED1 and blocks wash at 50 ms short")
			hud._hil_events[30].get_node("Short cleared").pressed.emit()
			var h31_clr: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h31_clr["led1_on"]) == 1.0 and float(h31_clr["status_short"]) == 0.0 and float(h31_clr["wash_w"]) == 0.0, "HIL-31 stays latched after short clears")
			_main_node.select_hil_scenario(31, true) # HIL-32
			hud._hil_events[31].get_node("KCMD2 EDM closed").pressed.emit()
			var h32_k2: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h32_k2["kcmd2_edm"]) == 1.0 and float(h32_k2["kcmd1_edm"]) == 0.0 and float(h32_k2["led1_on"]) == 0.0, "HIL-32 shows KCMD2 EDM closed while welded KCMD1 stays open")
			hud._hil_events[31].get_node("EDM fault (LED1)").pressed.emit()
			var h32_latch: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h32_latch["led1_on"]) == 1.0 and float(h32_latch["command"]) == 0.0 and float(h32_latch["actuator_w"]) == 0.0, "HIL-32 latches LED1 and cuts wash command at 50 ms")
			_main_node.select_hil_scenario(32, true) # HIL-33
			_assert_true(hud._hil_events[32].has_node("Command on"), "HIL-33 uses semantic 'Command on' event label")
			hud._hil_events[32].get_node("EDM fault (LED1)").pressed.emit()
			var h33_latch: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h33_latch["led1_on"]) == 1.0 and float(h33_latch["conv_v"]) == 0.0, "HIL-33 latches D06 LED1 and cuts CONV_M at 50 ms")
			hud._hil_events[32].get_node("Retry blocked").pressed.emit()
			var h33_retry: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h33_retry["led1_on"]) == 1.0 and float(h33_retry["conv_v"]) == 0.0, "HIL-33 keeps D06 CONV_M blocked on retry")
			# Wave 33: verify D06 SPR_BRK stop (HIL-34), paired status-wire short (HIL-35), and DIAL1 zero-start guard (HIL-36)
			_main_node.select_hil_scenario(33, true) # HIL-34
			hud._hil_events[33].get_node("Cmd off (BRK stuck)").pressed.emit()
			var h34_cmd: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h34_cmd["conv_v"]) == 0.0 and float(h34_cmd["brake_v"]) == 24.0, "HIL-34 stuck BRK_OUT holds 24 V on SPR_BRK after command off")
			hud._hil_events[33].get_node("PULL1 trip").pressed.emit()
			var h34_pull: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h34_pull["pull_trip"]) == 1.0 and float(h34_pull["brake_v"]) == 24.0, "HIL-34 PULL1 trips during stuck-BRK_OUT coast")
			hud._hil_events[33].get_node("SPR_BRK grips").pressed.emit()
			var h34_grip: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h34_grip["brake_v"]) == 0.0 and float(h34_grip["conv_v"]) == 0.0 and float(h34_grip["belt_mps"]) > 2.0, "HIL-34 cuts CONV_M and SPR_BRK before brake grips")
			hud._hil_events[33].get_node("Belt stopped").pressed.emit()
			var h34_stop: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h34_stop["belt_mps"]) == 0.0 and float(h34_stop["brake_v"]) == 0.0, "HIL-34 halts D06 conveyor to 0.0 m/s")
			_main_node.select_hil_scenario(34, true) # HIL-35
			hud._hil_events[34].get_node("Fault latched (LED1)").pressed.emit()
			var h35_latch: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h35_latch["led1_on"]) == 1.0 and float(h35_latch["fault_timer_ms"]) == 50.0 and float(h35_latch["mac_v"]) == 0.0, "HIL-35 latches D06 LED1 at 50 ms short and keeps MAC_P at 0 V")
			hud._hil_events[34].get_node("Short cleared").pressed.emit()
			var h35_clr: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h35_clr["led1_on"]) == 1.0 and float(h35_clr["status_short"]) == 0.0 and float(h35_clr["mac_v"]) == 0.0, "HIL-35 stays latched after short clears")
			_main_node.select_hil_scenario(35, true) # HIL-36
			_assert_true(hud._hil_events[35].has_node("Walk key in"), "HIL-36 uses semantic 'Walk key in' event label")
			hud._hil_events[35].get_node("DIAL1 zeroed").pressed.emit()
			var h36_zero: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h36_zero["conv_v"]) == 0.0 and float(h36_zero["dial_pct"]) == 0.0, "HIL-36 holds CONV_M at 0 V when DIAL1 zeroes")
			hud._hil_events[35].get_node("Walk started").pressed.emit()
			var h36_walk: Dictionary = hud._hil_panel.get_interpolated_sample()
			_assert_true(float(h36_walk["conv_v"]) == 48.0 and float(h36_walk["dial_pct"]) == 75.0, "HIL-36 energizes 48 V CONV_M after DIAL1 zero-start")
			print("HIL-01..HIL-36 · all 36 scenarios verified with step_keys & semantic event jumps")

			# Exit HIL Console -> resets D03 fold to 0 deg, resets D04 LOUV1 to 10 deg, restores pre-HIL machine_id ("d02"), and restores saved live cycle
			_main_node.set_hil_console_mode(false, 0, true)
			_assert_true(not _main_node.hil_console_mode, "HIL Console exited cleanly")
			_assert_true(not tunnel._d06_shutter.visible, "HIL exit clears the D06 shutter overlay")
			_assert_true(hud._live_controls.visible, "Exiting HIL restores live controls")
			_assert_true(_main_node.active_machine_id == "d02", "Important #7: exiting HIL restores pre-HIL machine_id (d02), got %s" % _main_node.active_machine_id)
			_assert_true(absf(_main_node._rigs["d03"]._parts["belt"].rotation.z) < 0.05, "Review Focus #1: exiting HIL resets D03 fold to 0 deg")
			if _main_node._rigs["d04"].has_method("get_louver_angle_deg"):
				_assert_true(
					absf(float(_main_node._rigs["d04"].get_louver_angle_deg()) - 10.0) < 1.0,
					"Review Focus #4: exiting HIL resets D04 LOUV1 to 10 deg, got %.2f" % float(_main_node._rigs["d04"].get_louver_angle_deg())
				)
			for _step_i in range(12):
				_main_node._process(0.1)
			_assert_true(_main_node._cycle.auto_cycle and _main_node._cycle.dog_present, "Exiting HIL restores live auto cycle & dog")
			_main_node._switch_to_single_machine("d06", true)
			_main_node.select_hil_scenario(0)
			_main_node.set_hil_console_mode(true, -1, true)
			_assert_true(_main_node.hil_scenario_index == 17, "Opening HIL on D06 loads its first case")
			_main_node.set_hil_console_mode(false, -1, true)
			# Live D04 power_loss / odor_fan_off opens rooftop LOUV1 from 10 -> 85 deg automatically
			_main_node._switch_to_single_machine("d04", true)
			_main_node._cycle.request_phase("WALK")
			for _k in range(10):
				_main_node._process(0.1)
			if _main_node._rigs["d04"].has_method("get_louver_angle_deg"):
				_assert_true(float(_main_node._rigs["d04"].get_louver_angle_deg()) <= 12.0, "Live D04 nominal WALK keeps LOUV1 cracked ~10 deg")
				_main_node._cycle.set_fault("power_loss", true)
				for _k in range(12):
					_main_node._process(0.1)
				_assert_true(
					float(_main_node._rigs["d04"].get_louver_angle_deg()) >= 83.0,
					"Live D04 power_loss snaps rooftop LOUV1 open to ~85 deg, got %.2f" % float(_main_node._rigs["d04"].get_louver_angle_deg())
				)
				_main_node._cycle.set_fault("power_loss", false)

	_verify_reset_controls()
	_verify_splash_wings()
	_verify_residential_rig()
	_main_node.queue_free()
	_finish()
	return false


const TRIPS := ["paw_guard_tripped", "power_loss"]


func _runs(ctrl) -> bool:
	return ctrl.gate_open or ctrl.scraper_active or ctrl.wash_active or ctrl.belt_speed_mps > 0.0


## The motors and valves. The dog moves the walking deck itself on every machine without a walk key.
func _powered(ctrl) -> bool:
	return ctrl.gate_open or ctrl.scraper_active or ctrl.wash_active or (ctrl.has_walk_key and ctrl.belt_speed_mps > 0.0)


## Clears a fault. After a trip, KEST1 must keep the machine stopped until RST1, and RST1 must start nothing.
func _clear_fault(ctrl, fault: String, phase: String, label: String) -> void:
	if not (ctrl.manual_reset and fault in TRIPS):
		ctrl.set_fault(fault, false)
		return
	ctrl.press_reset()
	_assert_true(ctrl.estop_open and not ctrl.reset_needed, label + ": a reset during the fault does nothing")
	ctrl.set_fault(fault, false)
	ctrl.request_phase(phase)
	ctrl.set_auto_cycle(true)
	ctrl.step(5.0)
	_assert_true(ctrl.phase == "FAULT_STOP" and ctrl.reset_needed and not (_runs(ctrl) or ctrl.auto_cycle), label + ": stays stopped until the reset")
	ctrl.press_reset()
	ctrl.step(5.0)
	_assert_true(ctrl.phase == "IDLE" and not (_runs(ctrl) or ctrl.reset_needed), label + ": the reset starts nothing")


## Every KSAFE1 input that opens on D01-D04 must keep capture and wash off for a full second.
## A trip opens KEST1 too, which waits for RST1 before that second starts.
func _verify_restart_hold(ctrl, by_id: Dictionary) -> void:
	for mid in ["d01", "d02", "d03", "d04"]:
		ctrl.configure_machine(by_id[mid])
		_assert_true(is_equal_approx(ctrl.restart_dwell_s, 1.0), "%s restart_dwell_s must be 1 s" % mid)
		_assert_true(ctrl.manual_reset, "%s must need a reset after an E-stop" % mid)
		var inputs: Array = ["occupancy_override", "paw_guard_tripped", "power_loss"]
		if mid == "d03":
			inputs.append("deck_stowed")
		for fault in inputs:
			for phase in ["WASTE_CAPTURE", "WASH_AND_DRY"]:
				var label: String = "%s %s after %s" % [mid, phase, fault]
				ctrl.request_phase(phase)
				ctrl.step(1.0)
				var washes: bool = phase == "WASH_AND_DRY"
				_assert_true(ctrl.wash_active == washes and ctrl.scraper_active != washes and not ctrl.interlock_blocked, label + ": runs before the fault")
				ctrl.set_fault(fault, true)
				ctrl.step(0.1)
				_assert_true(ctrl.interlock_blocked and not _powered(ctrl), label + ": stops at once")
				_clear_fault(ctrl, fault, phase, label)
				ctrl.request_phase(phase)
				ctrl.step(0.75)
				_assert_true(ctrl.restart_held and not _powered(ctrl), label + ": still held at 0.75 s")
				_assert_true("waits 10 s more" in ctrl.interlock_reason, label + ": says how long a real machine waits, got '%s'" % ctrl.interlock_reason)
				# A second trip during the hold starts the second again.
				ctrl.set_fault(fault, true)
				_clear_fault(ctrl, fault, phase, label + " again")
				ctrl.request_phase(phase)
				ctrl.step(0.75)
				_assert_true(ctrl.restart_held and not _powered(ctrl), label + ": a second trip restarts the hold")
				ctrl.step(0.25)
				_assert_true(ctrl.wash_active == washes and ctrl.scraper_active != washes and not ctrl.restart_held, label + ": runs after 1 s clear")

	# The dog standing on the pad opens the relay too, so an auto cycle waits before capture.
	ctrl.configure_machine(by_id["d02"])
	ctrl.request_phase("POTTY_PAUSE")
	ctrl.set_auto_cycle(true)
	ctrl.step(3.5)
	_assert_true(ctrl.phase == "WASTE_CAPTURE" and ctrl.restart_held, "auto cycle must hold as the dog steps off")
	ctrl.step(0.75)
	_assert_true(ctrl.restart_held and is_equal_approx(ctrl.phase_timer, 0.0), "the hold must not use up capture time")
	ctrl.step(0.25)
	_assert_true(ctrl.gate_open, "auto cycle captures after 1 s clear")
	ctrl.set_auto_cycle(false)

	# Folding the D03 deck opens KSAFE1 alone, so it needs no reset. It ends the cycle, so lowering the deck starts nothing.
	ctrl.configure_machine(by_id["d03"])
	for phase in ["WALK", "WASTE_CAPTURE", "WASH_AND_DRY"]:
		ctrl.set_auto_cycle(true)
		ctrl.request_phase(phase)
		ctrl.step(1.0)
		_assert_true(ctrl.auto_cycle and _runs(ctrl), "d03 %s runs before the fold" % phase)
		ctrl.set_fault("deck_stowed", true)
		_assert_true(ctrl.relay_summary() == "KEST1 closed | KSAFE1 open" and not (_runs(ctrl) or ctrl.reset_needed), "d03 folding in %s opens KSAFE1 alone" % phase)
		ctrl.set_auto_cycle(true)
		ctrl.request_phase(phase)
		_assert_true(not (_runs(ctrl) or ctrl.auto_cycle), "d03 must refuse %s while folded" % phase)
		ctrl.set_fault("deck_stowed", false)
		ctrl.step(30.0)
		_assert_true(ctrl.phase == "IDLE" and not (_runs(ctrl) or ctrl.auto_cycle), "d03 must not start by itself after a fold in %s" % phase)

	# A trip while it is folded still needs the reset, and lowering the deck afterward starts nothing.
	for fault in TRIPS:
		ctrl.set_fault("deck_stowed", true)
		ctrl.set_fault(fault, true)
		ctrl.set_auto_cycle(true)
		_assert_true(not ctrl.auto_cycle, "d03 must refuse Auto Cycle during %s" % fault)
		_clear_fault(ctrl, fault, "WASH_AND_DRY", "d03 folded, after %s" % fault)
		ctrl.set_fault("deck_stowed", false)
		ctrl.step(30.0)
		_assert_true(ctrl.phase == "IDLE" and not (_runs(ctrl) or ctrl.auto_cycle), "d03 must not start by itself after %s" % fault)

	# D05 has no relay, so nothing holds it.
	ctrl.configure_machine(by_id["d05"])
	ctrl.request_phase("WASTE_CAPTURE")
	ctrl.step(0.1)
	_assert_true(ctrl.gate_open and not ctrl.restart_held, "d05 has no restart hold")
	_assert_true(ctrl.relay_summary().is_empty(), "d05 lists no relays")
	ctrl.configure_machine(by_id["d02"])


## Pulling the walk key stops the motor belt. Putting it back must not start the belt again.
func _verify_walk_key(ctrl, by_id: Dictionary) -> void:
	for mid in ["d01", "d02", "d03", "d04", "d05", "d06"]:
		ctrl.configure_machine(by_id[mid])
		_assert_true(ctrl.has_walk_key == (mid in ["d02", "d06"]), "%s needs a walk key only if a motor drives its belt" % mid)
		ctrl.request_phase("IDLE")
		var idle_w: float = ctrl.power_draw_w
		ctrl.request_phase("WALK")
		ctrl.step(0.5)
		_assert_true(ctrl.belt_speed_mps > 0.0, mid + " walks before the key is pulled")
		ctrl.set_fault("walk_key_out", true)
		if not ctrl.has_walk_key:
			_assert_true(ctrl.belt_speed_mps > 0.0, mid + " deck is moved by the dog, not by a key")
			ctrl.set_fault("walk_key_out", false)
			continue
		_assert_true(ctrl.belt_speed_mps == 0.0 and not ctrl.kwalk1_closed, mid + " belt stops at once with the key out")
		_assert_true(is_equal_approx(ctrl.power_draw_w, idle_w), "%s belt motor must draw nothing with the key out, got %.1f W" % [mid, ctrl.power_draw_w - idle_w])
		ctrl.request_phase("WALK")
		ctrl.step(5.0)
		_assert_true(ctrl.belt_speed_mps == 0.0, mid + " cannot walk with the key out")
		ctrl.set_fault("walk_key_out", false)
		ctrl.step(5.0)
		_assert_true(ctrl.kwalk1_closed and ctrl.start_needed and ctrl.belt_speed_mps == 0.0, mid + " belt must not restart when the key goes back in")
		ctrl.request_phase("WALK")
		_assert_true(ctrl.belt_speed_mps > 0.0, mid + " walks again on a new request")

		# The same in an auto cycle, which must stop instead of walking again by itself.
		ctrl.request_phase("IDLE")
		ctrl.set_auto_cycle(true)
		_assert_true(ctrl.belt_speed_mps > 0.0, mid + " auto cycle walks")
		ctrl.set_fault("walk_key_out", true)
		ctrl.set_fault("walk_key_out", false)
		ctrl.step(10.0)
		_assert_true(not ctrl.auto_cycle and ctrl.belt_speed_mps == 0.0, mid + " auto cycle must end when the key is pulled")
		ctrl.set_auto_cycle(true)
		_assert_true(ctrl.auto_cycle and ctrl.belt_speed_mps > 0.0, mid + " auto cycle starts again on request")
		ctrl.set_auto_cycle(false)
	ctrl.configure_machine(by_id["d02"])


## D06 has no timed hold. RST1 must be pressed with the tunnel clear, and the press must start nothing.
func _verify_tunnel_reset(ctrl, by_id: Dictionary) -> void:
	ctrl.configure_machine(by_id["d06"])
	ctrl.request_phase("POTTY_PAUSE")
	ctrl.press_reset()
	ctrl.set_auto_cycle(true)
	ctrl.step(3.5)
	_assert_true(ctrl.phase == "WASTE_CAPTURE" and ctrl.reset_needed and not ctrl.auto_cycle, "d06 must wait for RST1 as the dog leaves, and an early press must not count")
	ctrl.set_auto_cycle(true)
	_assert_true(not ctrl.auto_cycle, "d06 must refuse Auto Cycle before RST1")
	ctrl.step(30.0)
	_assert_true(not (_runs(ctrl) or ctrl.auto_cycle), "d06 must not run before RST1")
	ctrl.press_reset()
	ctrl.step(30.0)
	_assert_true(ctrl.ksafe1_closed and ctrl.start_needed and not _runs(ctrl), "d06 reset must start nothing")
	ctrl.set_auto_cycle(true)
	_assert_true(ctrl.gate_open and ctrl.phase == "WASTE_CAPTURE", "d06 auto cycle continues where it stopped")
	ctrl.step(3.0)
	_assert_true(ctrl.wash_active and ctrl.phase == "WASH_AND_DRY", "d06 needs one reset while the tunnel stays clear")
	ctrl.set_fault("occupancy_override", true)
	_assert_true(not _runs(ctrl) and not ctrl.reset_needed, "d06 stops when a dog walks back in")
	ctrl.set_fault("occupancy_override", false)
	ctrl.step(30.0)
	_assert_true(ctrl.reset_needed and not (_runs(ctrl) or ctrl.auto_cycle), "d06 needs RST1 again after that dog leaves")

	# After a trip the first press closes KEST1 and the second closes KSAFE1.
	ctrl.set_fault("power_loss", true)
	ctrl.set_fault("power_loss", false)
	ctrl.press_reset()
	_assert_true(not ctrl.estop_open and not ctrl.ksafe1_closed, "d06 first press closes KEST1 only")
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(5.0)
	_assert_true(ctrl.reset_needed and not _runs(ctrl), "d06 needs a second press after a trip")
	ctrl.press_reset()
	ctrl.request_phase("WASH_AND_DRY")
	_assert_true(ctrl.wash_active, "d06 washes after the second press and a new request")
	ctrl.configure_machine(by_id["d02"])


## Random button presses against rules written down separately from the controller:
## power needs a closed relay, and a stop that waits for a person needs the reset and then a new start.
func _verify_relay_sequences(ctrl, by_id: Dictionary) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 23
	var total := 0
	var broken: Dictionary = {}
	var cleaned: Dictionary = {}
	var walked: Dictionary = {}
	for mid in ["d01", "d02", "d03", "d04", "d05", "d06"]:
		for fault in ctrl.faults:
			ctrl.faults[fault] = false
		ctrl.auto_cycle = false
		ctrl.phase = "IDLE"
		ctrl.configure_machine(by_id[mid])
		var has_estop: bool = mid != "d05"
		var has_key: bool = mid in ["d02", "d06"]
		var tripped := false  # KEST1 is open
		var tunnel_reset := false  # D06 only
		var may_run := false  # someone has asked for a phase since the last stop that needs a person
		# D06 cleans only after a reset and then a new request, so it needs a longer run to get there often.
		var actions: int = 16000 if mid == "d06" else 4000
		total += actions
		for i in range(actions):
			var powered_before: bool = _powered(ctrl)
			var action: int = rng.randi_range(0, 9)
			var passive_action := false
			if action <= 2:
				var fault: String = ctrl.faults.keys()[rng.randi_range(0, ctrl.faults.size() - 1)]
				ctrl.set_fault(fault, rng.randf() < 0.25)
				passive_action = true
			elif action <= 4:
				ctrl.request_phase(["IDLE", "WALK", "POTTY_PAUSE", "WASTE_CAPTURE", "WASH_AND_DRY", "ODOR_PURGE"][rng.randi_range(0, 5)])
				may_run = true
			elif action == 5:
				var trip_on: bool = ctrl.faults["paw_guard_tripped"] or ctrl.faults["power_loss"]
				var deck_clear: bool = ctrl.phase in ["WASTE_CAPTURE", "WASH_AND_DRY"] and not ctrl.faults["occupancy_override"]
				ctrl.press_reset()
				if tripped and not trip_on:
					tripped = false
				elif mid == "d06" and not tripped and deck_clear and not tunnel_reset:
					tunnel_reset = true
				passive_action = true
			elif action == 6:
				var on: bool = rng.randf() < 0.7
				ctrl.set_auto_cycle(on)
				may_run = may_run or on
			else:
				ctrl.step([0.05, 0.4, 1.0, 5.0][rng.randi_range(0, 3)])

			var clear: bool = ctrl.phase in ["WASTE_CAPTURE", "WASH_AND_DRY", "ODOR_PURGE"] and not ctrl.faults["occupancy_override"]
			var stopped: bool = ctrl.faults["paw_guard_tripped"] or (ctrl.faults["power_loss"] and mid != "d05")
			if has_estop and stopped:
				tripped = true
			if tripped or not clear:
				tunnel_reset = false
			var key_out: bool = has_key and ctrl.phase == "WALK" and ctrl.faults["walk_key_out"]
			var folded: bool = mid == "d03" and ctrl.faults["deck_stowed"]
			if stopped or tripped or key_out or folded or (mid == "d06" and ctrl.phase in ["WASTE_CAPTURE", "WASH_AND_DRY"] and not tunnel_reset):
				may_run = false

			var actuators: bool = ctrl.gate_open or ctrl.scraper_active or ctrl.wash_active
			var rules := {
				"an actuator ran without KSAFE1": actuators and not ctrl.ksafe1_closed,
				"an actuator ran with a dog on the deck": actuators and not clear,
				"the walking belt ran without KWALK1": has_key and ctrl.phase == "WALK" and ctrl.belt_speed_mps > 0.0 and not ctrl.kwalk1_closed,
				"KSAFE1 and KWALK1 closed together": ctrl.ksafe1_closed and ctrl.kwalk1_closed,
				"it ran with KEST1 open": tripped and _runs(ctrl),
				"it ran with the deck folded": folded and (_runs(ctrl) or ctrl.ksafe1_closed),
				"a load relay stayed closed after a trip": (stopped or tripped) and (ctrl.ksafe1_closed or ctrl.kwalk1_closed),
				"it started without a new request": _runs(ctrl) and not may_run,
				"D06 ran before RST1 with the tunnel clear": mid == "d06" and actuators and not tunnel_reset,
				"a reset or a fault switch started it": passive_action and _powered(ctrl) and not powered_before and mid != "d05",
				"KEST1 disagrees with the trip record": has_estop and ctrl.estop_open != tripped,
			}
			for rule in rules:
				if rules[rule]:
					broken["%s: %s" % [mid, rule]] = i
			if actuators:
				cleaned[mid] = int(cleaned.get(mid, 0)) + 1
			elif ctrl.belt_speed_mps > 0.0:
				walked[mid] = int(walked.get(mid, 0)) + 1
	_assert_true(broken.is_empty(), "random button presses broke relay rules: %s" % [broken])
	for mid in ["d01", "d02", "d03", "d04", "d05", "d06"]:
		_assert_true(int(cleaned.get(mid, 0)) > 50 and int(walked.get(mid, 0)) > 50, "%s must also run in the random sequences, cleaned %s and walked %s" % [mid, cleaned.get(mid, 0), walked.get(mid, 0)])
	for fault in ctrl.faults:
		ctrl.faults[fault] = false
	ctrl.auto_cycle = false
	ctrl.phase = "IDLE"
	ctrl.configure_machine(by_id["d02"])
	print("Relay rules · %d random actions checked on 6 machines" % total)


## The same stop, reset and start through the panel and the S key, and across a static view.
func _verify_reset_controls() -> void:
	var hud = _main_node._hud
	var cycle = _main_node._cycle
	var press_s := InputEventKey.new()
	press_s.keycode = KEY_S
	press_s.pressed = true
	for mid in ["d01", "d02", "d03", "d04", "d05", "d06"]:
		_main_node._switch_to_single_machine(mid, true)
		_main_node._sync_hud()
		_assert_true(hud._fault_checks["walk_key_out"].disabled == (mid not in ["d02", "d06"]), mid + " walk key box is live only with a walk key")
		_assert_true(not hud._reset_btn.visible, mid + " shows no reset button until it is needed")
	_main_node._switch_to_single_machine("d02", true)
	hud._phase_buttons["IDLE"].pressed.emit()
	hud._auto_btn.toggled.emit(true)
	_assert_true(hud._auto_btn.button_pressed and cycle.belt_speed_mps > 0.0, "panel starts the auto cycle")
	_assert_true(hud._telemetry_label.text.contains("KEST1 closed | KSAFE1 open | KWALK1 closed"), "panel lists the relays while walking, got '%s'" % hud._telemetry_label.text)

	hud._fault_checks["paw_guard_tripped"].toggled.emit(true)
	_assert_true(hud._interlock_banner.text.begins_with("SAFETY HALT") and not hud._reset_btn.visible, "a trip halts and offers no reset yet")
	_assert_true(not hud._auto_btn.button_pressed, "a trip switches Auto Cycle off on the panel")
	_assert_true(hud._telemetry_label.text.contains("KEST1 open | KSAFE1 open | KWALK1 open"), "panel lists every relay as open after a trip, got '%s'" % hud._telemetry_label.text)
	hud._fault_checks["paw_guard_tripped"].toggled.emit(false)
	_assert_true(hud._interlock_banner.text.begins_with("RESET NEEDED") and hud._reset_btn.visible, "the panel asks for the reset")
	hud._auto_btn.toggled.emit(true)
	_assert_true(not hud._auto_btn.button_pressed and cycle.phase == "FAULT_STOP", "Auto Cycle is refused before the reset")

	# Opening and closing a static view must not count as a reset.
	_main_node.set_hil_console_mode(true, 0, true)
	_assert_true(not hud._reset_btn.visible, "no reset inside the console")
	_main_node._unhandled_key_input(press_s)
	_main_node.set_hil_console_mode(false, -1, true)
	_main_node._process(0.1)
	_assert_true(cycle.estop_open and hud._reset_btn.visible, "the reset is still needed after the console closes")

	hud._reset_btn.pressed.emit()
	_main_node._process(5.0)
	_assert_true(cycle.phase == "IDLE" and not hud._reset_btn.visible and not _runs(cycle), "the button resets and starts nothing")
	hud._phase_buttons["WALK"].pressed.emit()
	hud._fault_checks["walk_key_out"].toggled.emit(true)
	_assert_true(hud._interlock_banner.text.begins_with("SAFETY HALT: WALK KEY OUT"), "panel names the pulled key, got '%s'" % hud._interlock_banner.text)
	hud._fault_checks["walk_key_out"].toggled.emit(false)
	_assert_true(hud._interlock_banner.text.begins_with("READY") and not _runs(cycle), "panel waits for a new start, got '%s'" % hud._interlock_banner.text)
	hud._phase_buttons["WALK"].pressed.emit()
	_assert_true(cycle.belt_speed_mps > 0.0, "a new request walks again")

	# D03 asks for the reset too. Folding its deck switches Auto Cycle off, and lowering it leaves the panel idle.
	_main_node._switch_to_single_machine("d03", true)
	hud._phase_buttons["IDLE"].pressed.emit()
	hud._fault_checks["paw_guard_tripped"].toggled.emit(true)
	hud._fault_checks["paw_guard_tripped"].toggled.emit(false)
	_assert_true(hud._interlock_banner.text.begins_with("RESET NEEDED") and hud._reset_btn.visible, "the D03 panel asks for the reset")
	_assert_true(hud._telemetry_label.text.contains("KEST1 open | KSAFE1 open"), "panel lists both D03 relays as open, got '%s'" % hud._telemetry_label.text)
	hud._reset_btn.pressed.emit()
	hud._auto_btn.toggled.emit(true)
	_assert_true(hud._auto_btn.button_pressed and not hud._reset_btn.visible, "D03 starts again after the reset")
	hud._fold_deck_btn.toggled.emit(true)
	_assert_true(hud._interlock_banner.text.contains("STOW1") and not (hud._auto_btn.button_pressed or hud._reset_btn.visible), "folding ends Auto Cycle and asks for no reset")
	hud._fold_deck_btn.toggled.emit(false)
	_main_node._process(5.0)
	_assert_true(cycle.phase == "IDLE" and not _runs(cycle) and hud._interlock_banner.text.begins_with("Interlocks: NOMINAL"), "lowering the D03 deck starts nothing, got '%s'" % hud._interlock_banner.text)

	# D06 stops its auto cycle as the dog leaves. The S key resets it, and Auto Cycle carries on from there.
	_main_node._switch_to_single_machine("d06", true)
	hud._phase_buttons["POTTY_PAUSE"].pressed.emit()
	hud._auto_btn.toggled.emit(true)
	_main_node._process(3.5)
	_main_node._process(0.1)
	_assert_true(not hud._auto_btn.button_pressed and hud._reset_btn.visible, "the panel shows that the D06 auto cycle stopped for a reset")
	_main_node._unhandled_key_input(press_s)
	_assert_true(hud._interlock_banner.text.begins_with("READY") and not hud._reset_btn.visible, "S resets D06 and starts nothing")
	_main_node.set_print_kit_mode(true, true)
	_main_node.set_print_kit_mode(false, true)
	_main_node._process(0.1)
	_assert_true(cycle.start_needed and not _runs(cycle), "D06 still waits for a start after a static view")
	hud._auto_btn.toggled.emit(true)
	_main_node._process(0.1)
	_assert_true(cycle.gate_open and cycle.phase == "WASTE_CAPTURE", "D06 carries on from the same phase, got %s (%s)" % [cycle.phase, cycle.interlock_reason])
	cycle.set_auto_cycle(false)
	_main_node._switch_to_single_machine("d02", true)


func _verify_pad_sweep(mid: String, preview: Dictionary) -> void:
	var hud = _main_node._hud
	var viewer = _main_node._test_rig
	var targets: Array = preview["sweep_at_plane_pct"]
	var old_protocol: int = viewer.protocol_index
	_assert_true(targets.size() == 101 and viewer.pose["step"] == 50, mid + " starts at center")
	var max_error := 0.0
	for step in range(101):
		hud._rig_travel.value = step
		var projection: Dictionary = viewer.pose
		_assert_true(projection["step"] == step and hud._pad_coverage.pose["step"] == step, mid + " synchronized slider")
		var error := absf(projection["at_plane_pct"] - targets[step])
		max_error = maxf(error, max_error)
		var box: AABB = viewer.get_fixture_aabb_world("occupancy_dummy_ballast_cradle")
		_assert_true(absf(box.get_center().x * 1000 - projection["center_x_mm"]) < 0.01, mid + " sweep X")
		_assert_true(absf(box.position.y * 1000 - projection["base_z_mm"]) < 0.01, mid + " sweep height")
		_assert_true(viewer.protocol_index == old_protocol, mid + " travel preserves protocol")
		_assert_true(not hud._rig_blocked, mid + " travel preserves unblocked proof status")
	_assert_true(max_error < 0.001, "%s sweep disagrees with Python by %.6f percentage points" % [mid, max_error])
	print("%s · 101 positions · max overlap difference %.6f percentage points" % [mid.to_upper(), max_error])
	var key := InputEventKey.new()
	key.pressed = true
	key.keycode = KEY_BRACKETRIGHT
	_main_node._unhandled_key_input(key)
	_assert_true(viewer.pose["step"] == 100, "Clamp travel at front")
	key.keycode = KEY_BRACKETLEFT
	_main_node._unhandled_key_input(key)
	_assert_true(viewer.pose["step"] == 99 and hud._rig_travel.value == 99, "Left bracket moves slider")
	hud._rig_travel.value = 0
	_main_node._unhandled_key_input(key)
	_assert_true(viewer.pose["step"] == 0, "Clamp travel at rear")
	key.keycode = KEY_BRACKETRIGHT
	_main_node._unhandled_key_input(key)
	_assert_true(viewer.pose["step"] == 1 and hud._rig_travel.value == 1, "Right bracket moves slider")


func _verify_approach(mid: String, fit: Dictionary) -> void:
	var viewer = _main_node._test_rig
	var hud = _main_node._hud
	var host = _main_node._rigs[mid]
	var gauge: Node3D = viewer._fixtures["paw_pinch_go_nogo_gauge"]
	var parked := gauge.transform
	var pairs := 0
	var local_tips := [Vector3(-78, 1.5, -40), Vector3(-32, 1.75, -34), Vector3(14, 2, -28)]
	for mode in ["tip", "row"]:
		hud._gauge_buttons[mode].pressed.emit()
		_assert_true(host.belt_isolated and hud._gauge_box.visible and not hud._opening_detail.visible, mid + " gauge view")
		_assert_true(host._parts["belt"].visible and not host._parts["frame"].visible and not viewer._locator.visible, "Only the belt and gauge remain")
		_assert_true(viewer.protocol_index == 1 and not hud._rig_blocked, "Approach preserves protocol and unblocked status")
		for kind in fit["gauge_approach"]:
			hud._opening_kinds[kind].pressed.emit()
			var count := int(fit["opening_screen"][kind]["count"])
			for b in range(3):
				hud._blade_buttons[b].pressed.emit()
				var cases: Array = fit["gauge_approach"][kind][b][mode]
				var remaining := []
				for outcome in cases:
					remaining.append(int(outcome["count"]))
				for i in range(count):
					hud._opening_map.picked.emit(i)
					var chosen: Dictionary = viewer.opening
					var state: Dictionary = chosen["approach"]
					var matched := false
					for j in range(cases.size()):
						if absf(cases[j]["above_mm"] - state["above"]) < 0.001 and cases[j]["touching_blades_mm"] == state["touching"]:
							remaining[j] -= 1
							matched = true
							break
					_assert_true(matched and state["mode"] == mode, "%s %s %s %d blade %d stop" % [mid, kind, mode, i, b])
					# These local coordinates are the CAD tip centers in the GLB pivot frame.
					var center: Vector2 = chosen["rect"].get_center()
					var anchor: int = b if mode == "tip" else 1
					for k in range(3):
						var actual: Vector3 = gauge.transform * (local_tips[k] * 0.001) * 1000
						var expected := Vector3(center.x + (b - k) * 0.25,
							chosen["height"] + state["stop"] + (k - b) * 6, -center.y - (k - anchor) * 46)
						_assert_true(actual.distance_to(expected) < 0.001, mid + " transformed tip center")
					pairs += 1
				_assert_true(remaining.all(func(n): return n == 0), mid + " approach counts match Python")
		var end_pose := gauge.transform
		var stop: float = viewer.opening["approach"]["stop"]
		for progress in [0, 50, 100]:
			hud._gauge_slider.value = progress
			var rise: float = (24.0 - stop) * (1.0 - progress * 0.01)
			var expected := end_pose.origin + Vector3.UP * rise * 0.001
			_assert_true(gauge.position.distance_to(expected) < 0.000001 and gauge.basis == end_pose.basis, "Rigid vertical motion")
			_assert_true(hud._gauge_diagram.opening["approach"]["progress"] == progress, "Gauge slider and diagram agree")
	hud._gauge_buttons["plan"].pressed.emit()
	_assert_true(not host.belt_isolated and host._parts["frame"].visible, "Plan restores frame")
	_assert_true(gauge.transform.is_equal_approx(parked) and not viewer._gauge_marks.visible, "Plan parks the gauge")
	_assert_true(not _main_node._camera_rig._gauge_view and viewer._locator.visible, "Restore deck camera and marker")
	print("%s · %d gauge approaches checked" % [mid.to_upper(), pairs])


func _verify_slot_depth(fit: Dictionary) -> void:
	var viewer = _main_node._test_rig
	var hud = _main_node._hud
	var host = _main_node._rigs["d02"]
	var gauge: Node3D = viewer._fixtures["paw_pinch_go_nogo_gauge"]
	var local_tips := [Vector3(-78, 1.5, -40), Vector3(-32, 1.75, -34), Vector3(14, 2, -28)]
	var counts := {"limit": 0, "slat": 0, "frame": 0, "belt": 0}
	var data: Dictionary = fit["slot_depth"]
	hud._opening_kinds["slots"].pressed.emit()
	hud._depth_button.pressed.emit()
	_assert_true(viewer.depth_active() and viewer.opening["approach"]["mode"] == "row", "Depth from plan centers row")
	_assert_true(host.slot_section_active() and host._parts["frame"].visible, "Cutaway shows the frame")
	_assert_true(hud._surface_buttons["limit"].text == "Limit · 75", "Count the unobstructed 4 mm sweeps")
	for outcome in ["belt", "frame", "limit"]:
		hud._surface_buttons[outcome].pressed.emit()
		var index: int = viewer.opening["index"]
		_assert_true(hud._opening_map.slot_surface(index) == outcome, "Jump to next " + outcome)
		_assert_true(index == {"belt": 84, "frame": 3, "limit": 6}[outcome], "Jump wraps to rear")
	var key := InputEventKey.new()
	key.pressed = true
	key.keycode = KEY_BRACKETLEFT
	_main_node._unhandled_key_input(key)
	_assert_true(viewer.depth_active() and viewer.opening["index"] == 5, "Bracket moves from limit to crossbar")
	for part in ["belt", "frame"]:
		var paint: ShaderMaterial = host._section_materials[part]
		_assert_true(absf(paint.get_shader_parameter("cut_x") + 0.4269) < 0.000001, "Section follows slot")
		_assert_true(paint.get_shader_parameter("is_frame") == (part == "frame"), "Color each assembly separately")
	for mode in ["tip", "row"]:
		hud._gauge_buttons[mode].pressed.emit()
		for b in range(3):
			hud._blade_buttons[b].pressed.emit()
			for i in range(87):
				hud._opening_map.picked.emit(i)
				var state: Dictionary = viewer.opening["approach"]
				var result: Dictionary = data["profiles"][int(data["profile_by_slot"][i])][mode][b]
				var surface: String = hud._opening_map.slot_surface(i)
				counts[surface] += 1
				_assert_true(state["depth_case"] == result and hud._surface_buttons[surface].visible, "Slot selection and map agree")
				var selected: Vector3 = gauge.transform * (local_tips[b] * 0.001) * 1000
				var center: Vector2 = viewer.opening["rect"].get_center()
				var shift := 0 if mode == "tip" else (b - 1) * 46
				var expected := Vector3(center.x, 260 - result["depth_mm"], -center.y - shift)
				_assert_true(selected.distance_to(expected) < 0.001, "Selected tip follows signed depth")
				for hit in result["contacts"]:
					var k := roundi((hit["blade_mm"] - 3) * 2)
					var tip: Vector3 = gauge.transform * (local_tips[k] * 0.001) * 1000
					_assert_true(absf(tip.y - (260 - hit["surface_depth_mm"])) < 0.001, "First touch on " + surface)
					_assert_true(state["touching"].has(hit["blade_mm"]), "Highlight contacting blade")
	_assert_true(counts == {"limit": 312, "slat": 174, "frame": 18, "belt": 18}, "All 522 rigid sweeps")
	hud._gauge_slider.value = 50
	var halfway: float = viewer.opening["approach"]["above"]
	_assert_true(absf(halfway - (24.0 - 5.194) / 2) < 0.001, "Slider interpolates to front roller")
	hud._depth_button.pressed.emit()
	_assert_true(not host.slot_section_active() and not host._parts["frame"].visible, "Restore belt-only view")
	_assert_true(viewer.opening["approach"]["stop"] == 0 and hud._gauge_slider.value == 50, "Restore surface stop at same progress")
	hud._depth_button.pressed.emit()
	hud._opening_kinds["gaps"].pressed.emit()
	_assert_true(not hud._depth_button.visible and not viewer.depth_active(), "No slot depth on gaps")
	_assert_true(host.belt_isolated and not host.slot_section_active(), "Gap view clears the section")
	hud._gauge_slider.value = 100
	hud._opening_kinds["slots"].pressed.emit()
	hud._depth_button.pressed.emit()
	hud._gauge_buttons["plan"].pressed.emit()
	for part in ["belt", "frame"]:
		for mesh in host._orig_part_mats[part]:
			_assert_true(mesh.material_override == null, "Restore " + part + " materials")
	_assert_true(not host.belt_isolated and host._parts["frame"].visible, "Leave section via plan")
	print("D02 · 522 slot depth sweeps checked")


func _verify_guard_check(fit: Dictionary) -> void:
	var viewer = _main_node._test_rig
	var hud = _main_node._hud
	var host = _main_node._rigs["d02"]
	var gauge: Node3D = viewer._fixtures["paw_pinch_go_nogo_gauge"]
	var parked := gauge.transform
	hud._opening_map.picked.emit(43)
	hud._guard_button.pressed.emit()
	_assert_true(viewer.guard_active() and host.guard_visible, "Open guard check from plan")
	_assert_true(host._parts["safety_guard"].visible and host._parts["frame"].visible, "Guard and frame band")
	_assert_true(not hud._gauge_slider.visible and hud._guard_diagram.visible, "Hold gauge at start")
	hud._find_overlap.pressed.emit()
	_assert_true(viewer.opening["index"] == 44 and viewer.opening["blade_index"] == 0, "Find next affected slot")
	_assert_true(viewer.opening["approach"]["mode"] == "tip", "Find overlap centers 3 mm tip")
	var count := 0
	var conflicts := 0
	var posts := 0
	for case in fit["guard_check"]["cases"]:
		var direction: int = case["direction_y"]
		if viewer.opening["approach"]["guard"]["direction"] != direction:
			hud._flip_button.pressed.emit()
		hud._gauge_buttons[case["mode"]].pressed.emit()
		var blade := roundi(2 * (case["blade_mm"] - 3))
		hud._blade_buttons[blade].pressed.emit()
		for i in range(87):
			hud._opening_map.picked.emit(i)
			var state: Dictionary = viewer.opening["approach"]
			var check: Dictionary = state["guard"]
			_assert_true(check["direction"] == direction and state["above"] == 24, "Guard check orientation and start")
			for part in case["slots_by_part"]:
				# JSON arrays store these slot numbers as floats.
				var expected: bool = case["slots_by_part"][part].has(float(i + 1))
				_assert_true(check["hits"].has(part) == expected, "Rod and " + part + " agree with Python")
			var overlap: bool = not check["hits"].is_empty()
			_assert_true(check["slots"].has(i) == overlap, "Map color follows section")
			conflicts += int(overlap)
			posts += int(check["hits"].has("frame"))
			# The rod end is at the gauge's +X end, with its axis 6 mm from the back.
			var end: Vector3 = gauge.transform * Vector3(0.105, 0.006, 0.023) * 1000
			var rect: Rect2 = check["footprint"]
			var expected_y: float = rect.end.y if direction > 0 else rect.position.y
			var expected_end := Vector3(rect.get_center().x, 347 - 6 * blade, -expected_y)
			_assert_true(end.distance_to(expected_end) < 0.001, "Gauge rod end follows plan")
			count += 1
	_assert_true(count == 1044 and conflicts == 57 and posts == 2, "Guard and post totals")
	hud._gauge_buttons["tip"].pressed.emit()
	hud._blade_buttons[0].pressed.emit()
	hud._opening_map.picked.emit(84)
	_assert_true(viewer.opening["approach"]["guard"]["hits"].is_empty(), "Reversed rod misses front edge at slot 85")
	hud._find_overlap.pressed.emit()
	_assert_true(viewer.opening["index"] == 0, "Search wraps at end of map")
	hud._depth_button.pressed.emit()
	_assert_true(viewer.depth_active() and not host.guard_visible and host.slot_section_active(), "Return to original depth orientation")
	_assert_true(hud._gauge_slider.visible and gauge.basis.x == Vector3.FORWARD, "Restore slider and +Y direction")
	hud._guard_button.pressed.emit()
	hud._opening_kinds["gaps"].pressed.emit()
	_assert_true(not host.guard_visible and not hud._guard_button.visible and not host._parts["frame"].visible, "Gap clears side section")
	hud._opening_kinds["slots"].pressed.emit()
	hud._guard_button.pressed.emit()
	hud._gauge_buttons["plan"].pressed.emit()
	for part in ["frame", "safety_guard", "belt"]:
		for mesh in host._orig_part_mats[part]:
			_assert_true(mesh.material_override == null, "Clear guard material on " + part)
	_assert_true(gauge.transform.is_equal_approx(parked), "Guard check restores fixture")
	print("D02 · %d rod placements · %d side overlaps · %d include a post" % [count, conflicts, posts])


func _verify_openings(mid: String, fit: Dictionary) -> void:
	var hud = _main_node._hud
	var viewer = _main_node._test_rig
	var screen: Dictionary = fit["opening_screen"]
	var before: int = viewer.pose["step"]
	var cradle := "occupancy_dummy_ballast_cradle"
	var ray: Vector3 = viewer.get_fixture_aabb_world(cradle).get_center() + Vector3.UP
	hud._rig_protocol_buttons[1].pressed.emit()
	_assert_true(hud._opening_detail.visible and not hud._rig_profile.visible, mid + " CTP-02 plan")
	_assert_true(not viewer._fixtures[cradle].visible and viewer.pick_fixture_by_ray(ray, Vector3.DOWN) == "", "Hidden cradle excluded from picking")
	_assert_true(hud._opening_kinds["slots"].visible == (mid == "d02"), mid + " slot availability")
	_assert_true(viewer.opening["kind"] == ("slots" if mid == "d02" else "gaps"), "Default group")
	var key := InputEventKey.new()
	key.pressed = true
	var pairs := 0
	for kind in ["gaps", "slots"]:
		var reference: Dictionary = screen[kind]
		var count := int(reference["count"])
		if count == 0:
			continue
		hud._opening_kinds[kind].pressed.emit()
		_assert_true(viewer.opening["group"].size() == count, "Map count for " + kind)
		# Pick both ends of the deck through the map, including the outer D02 lanes.
		var map = hud._opening_map
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = true
		var deck: Rect2 = map._deck()
		click.position = Vector2(deck.end.x - 1, deck.position.y + 1)
		map._gui_input(click)
		key.keycode = KEY_BRACKETRIGHT
		_main_node._unhandled_key_input(key)
		_assert_true(viewer.opening["index"] == count - 1, mid + " final " + kind)
		click.position = Vector2(deck.position.x + 1, deck.end.y - 1)
		map._gui_input(click)
		key.keycode = KEY_BRACKETLEFT
		_main_node._unhandled_key_input(key)
		_assert_true(viewer.opening["index"] == 0, mid + " first " + kind)
		key.keycode = KEY_BRACKETRIGHT
		_main_node._unhandled_key_input(key)
		_assert_true(viewer.opening["index"] == 1, "Bracket advances the opening")
		var max_step := 0.0
		var widest := 0.0
		for b in range(3):
			hud._blade_buttons[b].pressed.emit()
			var counts := {"clear": 0, "touch": 0, "overlap": 0}
			for i in range(count):
				map.picked.emit(i)
				var chosen: Dictionary = viewer.opening
				var rect: Rect2 = chosen["rect"]
				var pos: Vector3 = viewer._locator.position * 1000
				counts[chosen["relation"]] += 1
				pairs += 1
				widest = maxf(widest, rect.size.x)
				max_step = maxf(max_step, chosen["step"])
				_assert_true(chosen["blade_index"] == b and chosen["kind"] == kind and chosen["index"] == i, "Selection persists")
				_assert_true(viewer._locator.visible and Vector2(pos.x, -pos.z).distance_to(rect.get_center()) < 0.001, "Locator follows map")
				_assert_true(absf(pos.y - chosen["group"][i]["height"]) < 0.001, "Locator at upper edge")
				_assert_true(hud._opening_detail.selection["rect"] == rect and map.selection["rect"] == rect, "Plan and deck agree")
			# JSON counts are floats. Compare numeric values without requiring identical Variant types.
			for outcome in counts:
				var expected: float = reference["by_blade"][b][outcome]
				_assert_true(counts[outcome] == expected, "%s %s blade %d %s count" % [mid, kind, b, outcome])
		if kind == "gaps":
			_assert_true(absf(max_step - screen["max_height_step_mm"]) < 0.001, mid + " height change")
			_assert_true(absf(widest - screen["max_gap_width_mm"]) < 0.001, mid + " maximum gap")
		else:
			_assert_true(absf(widest - 14.7) < 0.001, "Slot widths independent of gap limit")
	_assert_true(viewer.protocol_index == 1 and not hud._rig_blocked, "Inspection preserves protocol and unblocked status")
	_verify_approach(mid, fit)
	_assert_true(hud._depth_button.visible == (mid == "d02"), "Depth only on D02 slots")
	if mid == "d02":
		_verify_slot_depth(fit)
		_verify_guard_check(fit)
	_verify_zone_modes(mid, fit)
	hud._rig_fixture_buttons["paw_pinch_go_nogo_gauge"].pressed.emit()
	_assert_true(hud._opening_detail.visible and viewer.protocol_index == -1, "Gauge inspection shares opening controls")
	hud._gauge_buttons["tip"].pressed.emit()
	_main_node.select_inspected_fixture("")
	_assert_true(not hud._gauge_box.visible and not _main_node._rigs[mid].belt_isolated, "Clearing the gauge restores host")
	_assert_true(viewer.opening.is_empty() and not viewer._locator.visible and not hud._opening_detail.visible, "Clear opening")
	_assert_true(viewer.pick_fixture_by_ray(ray, Vector3.DOWN) == cradle and viewer.pose["step"] == before, "Restore previous cradle position")
	print("%s · %d opening and blade pairs checked" % [mid.to_upper(), pairs])


func _world_points(node: Node3D, xf: Transform3D) -> PackedVector3Array:
	var points := PackedVector3Array()
	if node is MeshInstance3D:
		points = xf * node.mesh.get_faces()
	for child in node.get_children():
		if child is Node3D:
			points.append_array(_world_points(child, xf * child.transform))
	return points


func _verify_splash_wings() -> void:
	# D03's wings are cut out of one mesh. They swing in before the deck rises and come out only once it is down.
	_main_node._switch_to_single_machine("d03", true)
	_main_node.set_dog_size("medium_22kg")
	_main_node.set_deck_folded(false, true)
	var rig = _main_node._rigs["d03"]
	_assert_true(rig._d03_wings.size() == 2 and _main_node._rigs["d02"]._d03_wings.is_empty(), "Only D03 has swinging wings")
	var guard: Node3D = rig._parts["safety_guard"]
	var fresh: Node3D = load("res://scripts/catalog_loader.gd").load_glb_scene(rig.machine_data["model_res_path"])
	var drawn := _world_points(fresh.find_child("safety_guard", true, false), Transform3D())
	var shown := _world_points(guard, Transform3D())
	fresh.free()
	_assert_true(drawn.size() == shown.size() and drawn.size() > 0, "Splitting the wings off loses no triangle (%d, %d)" % [drawn.size(), shown.size()])
	var box := AABB(drawn[0], Vector3.ZERO)
	var split := AABB(shown[0], Vector3.ZERO)
	for i in range(drawn.size()):
		box = box.expand(drawn[i])
		split = split.expand(shown[i])
	_assert_true(box.position.distance_to(split.position) < 0.0001 and box.size.distance_to(split.size) < 0.0001, "The wings stay where the model has them")

	_main_node.set_deck_folded(true, false)
	var second_waits := true
	for i in range(60):
		_main_node._process(0.05)
		second_waits = second_waits and (rig._d03_wings[1].rotation.y == 0.0 or absf(rig._d03_wings[0].rotation.y) > deg_to_rad(101.9))
		_assert_true(rig._fold_amount == 0.0 or rig._wing_amount == 1.0, "The deck waits for both wings")
	_assert_true(second_waits, "One wing goes in behind the other")
	_assert_true(rig._fold_amount == 1.0 and rig._wing_amount == 1.0, "Folded with both wings in")
	var wings_front := -INF
	for wing in rig._d03_wings:
		for p in _world_points(wing, guard.transform * wing.transform):
			if p.y < 0.35:
				wings_front = maxf(wings_front, p.x)
	var deck_rear := INF
	for p in _world_points(rig._parts["belt"], rig._parts["belt"].transform):
		if absf(p.z) < 0.283 and p.y > 0.19 and p.y < 0.35:
			deck_rear = minf(deck_rear, p.x)
	_assert_true(deck_rear - wings_front > 0.010 and deck_rear - wings_front < 0.016, "The folded deck clears the wings by %.1f mm" % ((deck_rear - wings_front) * 1000.0))

	_main_node.set_deck_folded(false, false)
	_main_node._cycle.request_phase("WALK")
	for i in range(60):
		_main_node._process(0.05)
		_assert_true(rig._fold_amount == 0.0 or rig._wing_amount == 1.0, "The wings wait until the deck is down")
		_assert_true(rig._wing_amount < 0.05 or not rig._dog_anim.visible, "No dog while a wing swings")
	_assert_true(rig._wing_amount == 0.0 and rig._d03_wings[0].rotation.y == 0.0 and rig._d03_wings[1].rotation.y == 0.0, "Both wings are out again")
	_assert_true(rig._dog_anim.visible, "The dog is back once the wings are out")

	# The safety test that folds the deck starts with both wings in and the deck flat.
	_main_node.set_hil_console_mode(true, 9, true)
	_main_node.set_hil_progress(0.0)
	_assert_true(rig._wing_amount == 1.0 and absf(rig._parts["belt"].rotation.z) < 0.05, "HIL-10 starts with the wings in")
	_main_node.set_hil_console_mode(false, 0, true)
	_assert_true(rig._wing_amount == 0.0, "Leaving the test swings the wings out")


func _verify_residential_rig() -> void:
	var hud = _main_node._hud
	var viewer = _main_node._test_rig
	var cradle := "occupancy_dummy_ballast_cradle"
	_main_node._switch_to_single_machine("d03", true)
	_main_node.set_deck_folded(true, true)
	hud.test_rig_toggled.emit(true)
	_assert_true(_main_node.test_rig_layout == "d03_overlay", "T opens the selected residential machine")
	_assert_true(not _main_node.deck_folded and _main_node._rigs["d03"]._fold_amount == 0.0, "CTP deploys D03")
	_main_node.set_deck_folded(true, true)
	_main_node.set_exploded(0.8)
	_assert_true(not _main_node.deck_folded and _main_node.exploded_amount == 0.0, "Keep overlays deployed and assembled")
	_assert_true(hud._rig_layout_buttons.size() == 6, "Kit plus five residential decks")
	for mid in ["d01", "d02", "d03", "d04", "d05"]:
		hud._rig_layout_buttons[mid + "_overlay"].pressed.emit()
		_assert_true(viewer.host_id() == mid and _main_node.active_machine_id == mid, mid + " overlay host")
		_assert_true(not _main_node._cycle.dog_present and not _main_node._rigs[mid].is_animated_dog_active(), mid + " empty deck")
		_assert_true(not hud._live_controls.visible and not hud._telemetry_box.visible, mid + " no live readings")
		for key in _main_node._rigs:
			_assert_true(_main_node._rigs[key].visible == (mid == key), mid + " only selected host visible")
		var fit: Dictionary = viewer.rig_data["deck_fit_verification"][mid]
		hud._rig_protocol_buttons[5].pressed.emit()
		_verify_pad_sweep(mid, fit["preview"])
		for pose in ["rear", "center", "front"]:
			hud._rig_pose_buttons[pose].pressed.emit()
			var expected: Dictionary = fit["preview"]["poses"][pose]
			var box: AABB = viewer.get_fixture_aabb_world(cradle)
			_assert_true(absf(box.get_center().x * 1000 - expected["center_x_mm"]) < 0.01, mid + " " + pose + " X")
			_assert_true(absf(box.position.y * 1000 - expected["base_z_mm"]) < 0.01, mid + " " + pose + " height")
			_assert_true(absf(hud._rig_profile.pose["center_x_mm"] - expected["center_x_mm"]) < 0.001 and hud._rig_profile.fit == fit, "Chart follows " + pose)
			var names := ["rear_left", "rear_right", "front_left", "front_right"]
			for k in range(4):
				var pad: Dictionary = hud._pad_coverage.pose["pads"][k]
				var reference: Dictionary = expected["pads"][names[k]]
				for field in ["gap_mm", "at_plane_mm2", "below_mm2", "opening_mm2"]:
					_assert_true(absf(pad[field] - reference[field]) < 0.01, mid + " " + pose + " " + names[k] + " " + field)
			_assert_true(hud._rig_travel.value == viewer.pose["step"], mid + " preset updates travel")
		_verify_openings(mid, fit)
		for i in range(6):
			hud._rig_protocol_buttons[i].pressed.emit()
			var row: Dictionary = viewer.rig_data["ctp_protocol_matrix"][i]
			var assignment: Dictionary = row["by_machine"][mid]
			_assert_true(hud._inspector_title.text.contains(row["test_id"]), mid + " protocol picker")
			_assert_true(viewer.protocol_index == i and viewer.selected_fixture_name == "", "Protocol clears fixture")
			_assert_true(not hud._interlock_banner.text.contains("blocked"), mid + " upgraded 75.0 kg cradle clears proof target")
			for name in viewer._labels:
				var assigned: bool = name in assignment["rig_fixtures"]
				var label: Label3D = viewer._labels[name]
				_assert_true(label.text.contains(row["test_id"]) == assigned, mid + " label " + name)
				_assert_true((label.modulate.r > 0.9) == assigned, mid + " highlight " + name)
		if mid == "d04":
			_assert_true(viewer._labels[cradle].text.contains("CTP-06"), "D04 assigns upgraded 75.0 kg cradle to CTP-06")
		hud._rig_fixture_buttons[cradle].pressed.emit()
		_assert_true(viewer.selected_fixture_name == cradle and viewer.protocol_index == -1, "Fixture clears protocol")
		_assert_true(hud._inspector_body.text.contains("75.0 kg"), mid + " inspector shows 75.0 kg capacity")
		_verify_fixture_fits(mid, fit)
	hud._rig_protocol_buttons[1].pressed.emit()
	hud._rig_layout_buttons["d01_overlay"].pressed.emit()
	hud._rig_protocol_buttons[1].pressed.emit()
	hud._rig_zone_buttons["grate"].pressed.emit()
	_assert_true(viewer.zone_mode == "grate", "D01 enters grate zone mode before deck switch")
	hud._rig_layout_buttons["d02_overlay"].pressed.emit()
	_assert_true(viewer.zone_mode == "" and viewer.opening["kind"] == "slots", "New deck refreshes map and resets grate zone mode")
	hud._gauge_buttons["row"].pressed.emit()
	hud._depth_button.pressed.emit()
	hud._rig_layout_buttons["d04_overlay"].pressed.emit()
	_assert_true(not _main_node._rigs["d02"].slot_section_active() and not hud._depth_button.visible, "Deck switch clears cutaway")
	_assert_true(not viewer.approaching() and not _main_node._rigs["d02"].belt_isolated, "Changing decks clears approach")
	_assert_true(viewer.opening["kind"] == "gaps" and not hud._rig_blocked, "No stale slots and unblocked proof on D04")
	hud._rig_layout_buttons["standalone"].pressed.emit()
	hud._rig_fixture_buttons["paw_pinch_go_nogo_gauge"].pressed.emit()
	_assert_true(viewer.opening.is_empty() and not hud._opening_detail.visible and not viewer._locator.visible, "No map on loose kit")
	_assert_true(not hud._rig_profile.visible and viewer.host_id().is_empty(), "Standalone kit clears overlay")
	hud.test_rig_toggled.emit(false)
	_main_node._switch_to_single_machine("d06", true)
	hud.test_rig_toggled.emit(true)
	_assert_true(_main_node.test_rig_layout == "standalone", "Commercial tunnel has no residential overlay")
	hud.test_rig_toggled.emit(false)
	_assert_true(hud._live_controls.visible and not hud._rig_layout_box.visible, "Live controls return on exit")


func _verify_zone_modes(mid: String, fit: Dictionary) -> void:
	var hud = _main_node._hud
	var viewer = _main_node._test_rig
	_assert_true(hud._zone_modes.visible and hud._rig_zone_buttons["apron"].visible, mid + " Aprons button visible in CTP-02")
	var has_grate := bool(fit["relief_grate"]["present"])
	_assert_true(hud._rig_zone_buttons["grate"].visible == has_grate, mid + " Grate button matches relief_grate.present")
	var opening_pos: Vector3 = viewer._locator.position
	var opening_size: Vector3 = (viewer._locator.mesh as BoxMesh).size
	hud._rig_zone_buttons["apron"].pressed.emit()
	_assert_true(viewer.zone_mode == "apron_front" and hud._zone_diagram.visible and hud._apron_end_row.visible, mid + " Front apron mode active")
	_assert_true(not hud._opening_detail.visible and viewer._locator.visible, mid + " Apron replaces plan detail and keeps 3D locator")
	var mat := viewer._locator.material_override as StandardMaterial3D
	_assert_true(mat != null and mat.albedo_color.a < 0.5, "%s Front apron locator uses translucent alpha (got %.2f)" % [mid, mat.albedo_color.a if mat != null else -1.0])
	_assert_true(viewer._locator.position.distance_to(opening_pos) > 0.05, "%s Front apron moves 3D locator to deck end" % mid)
	_assert_true(hud._inspector_body.text.contains("Covered apron blocks Ø12 mm probe") and hud._inspector_body.text.contains("slat-corner") and hud._inspector_body.text.contains("0.0 mm solid overlap"), "%s Front apron text mismatch: %s" % [mid, hud._inspector_body.text])
	hud._rig_zone_buttons["rear"].pressed.emit()
	_assert_true(viewer.zone_mode == "apron_rear" and hud._zone_diagram.mode == "apron_rear", mid + " Rear apron mode active")
	_assert_true(hud._inspector_body.text.contains("Covered apron blocks Ø12 mm probe") and hud._inspector_body.text.contains("slat-corner") and hud._inspector_body.text.contains("0.0 mm solid overlap"), "%s Rear apron text mismatch: %s" % [mid, hud._inspector_body.text])
	# Wave 20: Aprons -> Center tip -> Plan must restore the selected opening locator (not stale apron slab)
	hud._gauge_buttons["tip"].pressed.emit()
	_assert_true(viewer.approaching() and viewer.zone_mode == "", mid + " Center tip exits apron zone mode")
	hud._gauge_buttons["plan"].pressed.emit()
	_assert_true(viewer.zone_mode == "" and viewer._locator.position.distance_to(opening_pos) < 0.001, "%s Plan restores opening locator position after Apron->Tip->Plan (got %s vs %s)" % [mid, viewer._locator.position, opening_pos])
	_assert_true(((viewer._locator.mesh as BoxMesh).size - opening_size).length() < 0.001, "%s Plan restores opening locator size" % mid)
	_assert_true(mat != null and is_equal_approx(mat.albedo_color.a, 1.0), "%s Plan restores opaque gold locator" % mid)
	if has_grate:
		hud._rig_zone_buttons["grate"].pressed.emit()
		_assert_true(viewer.zone_mode == "grate" and hud._zone_diagram.mode == "grate" and not hud._apron_end_row.visible, mid + " Rear grate mode active")
		_assert_true(hud._inspector_body.text.contains("0.0 mm carbon-plenum overlap") and hud._inspector_body.text.contains("3.0 mm thick"), "%s Relief grate text mismatch: %s" % [mid, hud._inspector_body.text])
		# Switching CTP-02 (in Grate zone) -> Gap gauge fixture must clear zone_mode and restore opening locator
		hud._rig_fixture_buttons["paw_pinch_go_nogo_gauge"].pressed.emit()
		_assert_true(viewer.zone_mode == "" and not hud._zone_diagram.visible and viewer._locator.position.distance_to(opening_pos) < 0.001, "%s Gap gauge click clears stale grate zone mode" % mid)
		hud._rig_protocol_buttons[1].pressed.emit()
	hud._gauge_buttons["plan"].pressed.emit()
	_assert_true(viewer.zone_mode == "" and not hud._zone_diagram.visible and hud._opening_detail.visible, mid + " Plan exits zone mode cleanly")


func _verify_fixture_fits(mid: String, fit: Dictionary) -> void:
	var hud = _main_node._hud
	var ff: Dictionary = fit["fixture_fits"]
	hud._rig_fixture_buttons["sto_drop_timer_mount"].pressed.emit()
	_assert_true(hud._zone_diagram.visible and hud._zone_diagram.mode == "timer_clamp" and not hud._rig_profile.visible, mid + " Timer clamp diagram visible")
	_assert_true(hud._inspector_body.text.contains("zero end-threading") and hud._inspector_body.text.contains("40 mm open C-jaw"), "%s Timer clamp mismatch: %s" % [mid, hud._inspector_body.text])
	if mid == "d03":
		_assert_true(hud._inspector_body.text.contains("92 mm span >= 76 mm"), "D03 timer clamp clears 92 mm leg span with 76 mm collar")
	elif mid == "d04":
		_assert_true(hud._inspector_body.text.contains("38 mm"), "D04 timer clamp fits 38 mm front portal jamb wall")
	hud._rig_fixture_buttons["pedal_abuse_load_adapter"].pressed.emit()
	_assert_true(hud._zone_diagram.visible and hud._zone_diagram.mode == "pedal_adapter", mid + " Pedal adapter diagram visible")
	if mid == "d05":
		_assert_true(hud._inspector_body.text.contains("+3.0 mm flush") and hud._inspector_body.text.contains("+1.0 mm centered"), "D05 pedal adapter clears -Y birch cheek flush and centered")
	hud._rig_fixture_buttons["smoke_tracer_plenum_shroud"].pressed.emit()
	_assert_true(hud._zone_diagram.visible and hud._zone_diagram.mode == "plenum_shroud", mid + " Plenum shroud diagram visible")
	var margin_str := "+%.0f mm" % float(ff["plenum_shroud"]["aperture_margin_mm"])
	_assert_true(hud._inspector_body.text.contains(margin_str), "%s Shroud inspector includes %s margin (got: %s)" % [mid, margin_str, hud._inspector_body.text])
	if mid == "d04":
		_assert_true(hud._inspector_body.text.contains("LOUV1"), "D04 shroud includes LOUV1 hinge-pin note")
	elif mid == "d05":
		_assert_true(hud._inspector_body.text.contains("280 × 320 mm") and hud._inspector_body.text.contains("zero overhang"), "D05 shroud seats on flush -X chimney face with zero overhang")
	elif mid in ["d01", "d02"]:
		_assert_true(hud._inspector_body.text.contains("zero splash-guard overlap"), mid + " shroud reports zero splash-guard overlap")
	# Wave 20: CTP-05 protocol selection activates plenum_shroud diagram by test_id; CTP-06 restores profile & humanizes label
	hud._rig_protocol_buttons[4].pressed.emit()
	_assert_true(hud._zone_diagram.visible and hud._zone_diagram.mode == "plenum_shroud", mid + " CTP-05 protocol shows plenum_shroud diagram")
	hud._rig_protocol_buttons[5].pressed.emit()
	_assert_true(hud._rig_profile.visible and not hud._zone_diagram.visible, mid + " CTP-06 protocol restores profile chart")
	if mid == "d04":
		_assert_true(not hud._inspector_body.text.contains("heavy_gravity_base_with_lockable_transport_casters") and hud._inspector_body.text.contains("heavy gravity base with lockable transport casters"), "D04 CTP-06 humanizes anchoring label")
	hud._rig_fixture_buttons["occupancy_dummy_ballast_cradle"].pressed.emit()
	_assert_true(hud._rig_profile.visible and not hud._zone_diagram.visible, mid + " Cradle restores profile chart")


func _finish() -> void:
	if _failures.is_empty():
		print("GODOT HEADLESS VERIFY PASS: 8/8 GLBs loaded, 48/48 articulated parts + 6 CTP fixtures, 505 cradle positions, 537 opening and blade pairs, 1074 gauge approaches, 522 slot depth sweeps, 1044 rod placements, 10 deck-end roller aprons, 4 rear relief grates, 15 fixture-fit checks, 30 protocol assignments + 20 FDM printables bound, all %d HIL scenarios with step_keys & event jumps, D06 shutter, 6/6 Build Guides (D01-D06), D04 LOUV1, D03 fold/STOW1 & splash wings, Print Kit & ray-pick assertions passed." % _main_node._hil_scenarios.size())
		quit(0)
	else:
		printerr("GODOT HEADLESS VERIFY FAILED (%d failures)" % _failures.size())
		quit(1)
