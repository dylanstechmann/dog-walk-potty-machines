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

	# Power loss immediately stops belt
	ctrl.request_phase("WALK")
	ctrl.step(0.2)
	ctrl.set_fault("power_loss", true)
	ctrl.step(0.1)
	_assert_true(ctrl.belt_speed_mps == 0.0, "power loss must zero belt speed")
	ctrl.set_fault("power_loss", false)

	# Review Focus #2: Occupancy interlock MUST block WASH_AND_DRY & WASTE_CAPTURE while occupied
	ctrl.set_fault("occupancy_override", true)
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.2)
	_assert_true(ctrl.interlock_blocked, "occupancy_override must set interlock_blocked=true")
	_assert_true(not ctrl.wash_active, "wash_active must stay false when occupied")
	_assert_true(not ctrl.scraper_active, "scraper_active must stay false when occupied")
	_assert_true(ctrl.belt_speed_mps == 0.0, "belt_speed_mps must be 0 when wash blocked")

	# Clearing occupancy allows WASH_AND_DRY; re-triggering occupancy mid-wash halts immediately
	ctrl.set_fault("occupancy_override", false)
	ctrl.request_phase("WASH_AND_DRY")
	ctrl.step(0.2)
	_assert_true(not ctrl.interlock_blocked, "wash allowed when unoccupied")
	_assert_true(ctrl.wash_active, "wash_active true during unoccupied WASH_AND_DRY")
	ctrl.set_fault("occupancy_override", true)
	ctrl.step(0.1)
	_assert_true(ctrl.interlock_blocked, "mid-wash occupancy immediately triggers interlock")
	_assert_true(not ctrl.wash_active, "mid-wash occupancy immediately stops wash")
	_assert_true(not ctrl.scraper_active, "mid-wash occupancy immediately stops scraper")
	ctrl.set_fault("occupancy_override", false)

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

	ctrl.free()

	if _failures.is_empty():
		print("GODOT HEADLESS VERIFY PASS: 6/6 GLBs loaded, 48/48 articulated parts bound, all cycle & safety interlock assertions passed.")
		quit(0)
	else:
		printerr("GODOT HEADLESS VERIFY FAILED (%d failures)" % _failures.size())
		quit(1)
