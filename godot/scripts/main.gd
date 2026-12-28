class_name MainSimulator
extends Node3D
## Main scene orchestrating the 6 OpenSCAD-built dog walk-and-potty machines,
## live CycleController, AirflowVisualizer, FluidVisualizer, CTP-01..06 TestRigViewer,
## CameraRig, Showroom toggle, clickable 3D BOM/STO part inspector, and live HUD sparklines.

const CatalogLoaderScript := preload("res://scripts/catalog_loader.gd")
const MachineRigScript := preload("res://scripts/machine_rig.gd")
const CycleControllerScript := preload("res://scripts/cycle_controller.gd")
const AirflowVisualizerScript := preload("res://scripts/airflow_visualizer.gd")
const FluidVisualizerScript := preload("res://scripts/fluid_visualizer.gd")
const TestRigViewerScript := preload("res://scripts/test_rig_viewer.gd")
const PrintableKitViewerScript := preload("res://scripts/printable_kit_viewer.gd")
const CameraRigScript := preload("res://scripts/camera_rig.gd")
const HUDControllerScript := preload("res://scripts/hud_controller.gd")

const SHOWROOM_GRID_POSITIONS := [
	Vector3(-2.35, 0.0, -1.25),
	Vector3(0.0, 0.0, -1.25),
	Vector3(2.35, 0.0, -1.25),
	Vector3(-2.35, 0.0, 1.35),
	Vector3(0.0, 0.0, 1.35),
	Vector3(2.55, 0.0, 1.35),
]

var catalog: Dictionary = {}
var machines_by_id: Dictionary = {}
var machine_order: Array[String] = []
var active_machine_id: String = "d02"
var active_dog_size: String = "medium_22kg"
var showroom_mode: bool = false
var test_rig_mode: bool = false
var test_rig_layout: String = "standalone"
var build_guide_mode: bool = false
var build_guide_stage_index: int = 0
var print_kit_mode: bool = false
var hil_console_mode: bool = false
var hil_scenario_index: int = 0
var hil_progress: float = 0.65
var hil_playing: bool = false
var hil_material_refresh_count: int = 0
var exploded_amount: float = 0.0
var cutaway_enabled: bool = false
var deck_folded: bool = false
var envelope_visible: bool = true
var inspected_part_name: String = ""
var inspected_fixture_name: String = ""
var inspected_printable_name: String = ""

var _rigs: Dictionary = {}
var _hil_scenarios: Array = []
var _cycle: CycleControllerScript
var _airflow: AirflowVisualizerScript
var _fluid: FluidVisualizerScript
var _test_rig: TestRigViewerScript
var _printable_kit: PrintableKitViewerScript
var _camera_rig: CameraRigScript
var _hud: HUDControllerScript
var _stage: Node3D
var _has_saved_live_cycle: bool = false
var _saved_auto_cycle: bool = true
var _saved_phase: String = "WALK"
var _saved_faults: Dictionary = {}
var _saved_hil_machine_id: String = ""
var _hil_bound_scenario_id: String = ""


func _ready() -> void:
	_setup_studio_environment()
	catalog = CatalogLoaderScript.load_catalog()
	var machines: Array = catalog.get("machines", [])
	var envelopes: Dictionary = catalog.get("dog_envelopes", {})

	_stage = get_node("Stage") as Node3D
	_cycle = get_node("CycleController") as CycleControllerScript
	_airflow = get_node("AirflowVisualizer") as AirflowVisualizerScript
	_fluid = get_node("FluidVisualizer") as FluidVisualizerScript
	_test_rig = get_node("TestRigViewer") as TestRigViewerScript
	_printable_kit = get_node("PrintableKitViewer") as PrintableKitViewerScript
	_camera_rig = get_node("CameraRig") as CameraRigScript
	_hud = get_node("HUDController") as HUDControllerScript

	for i in range(machines.size()):
		var m: Dictionary = machines[i]
		var mid: String = str(m["machine_id"])
		machines_by_id[mid] = m
		machine_order.append(mid)

		var rig := MachineRigScript.new()
		rig.name = "Rig_" + mid.to_upper()
		_stage.add_child(rig)
		rig.load_machine(m, envelopes)
		_rigs[mid] = rig

	_test_rig.load_rig(catalog.get("ctp_test_rig", {}), machines_by_id)
	_test_rig.visible = false
	_printable_kit.load_kit(catalog.get("printable_kit", {}))
	_printable_kit.visible = false
	_hil_scenarios = catalog.get("safety_hil", {}).get("scenarios", [])

	_hud.build_ui(machines, _hil_scenarios, _test_rig.rig_data)
	_connect_hud()

	select_machine("d02", true)
	_cycle.set_auto_cycle(true)
	_sync_hud()


func _connect_hud() -> void:
	_hud.machine_selected.connect(func(mid: String): _switch_to_single_machine(mid))
	_hud.dog_size_selected.connect(func(sid: String): set_dog_size(sid))
	_hud.phase_requested.connect(func(pname: String):
		_cycle.set_auto_cycle(false)
		_cycle.request_phase(pname)
		_sync_hud()
	)
	_hud.auto_cycle_toggled.connect(func(on: bool):
		_cycle.set_auto_cycle(on)
		_sync_hud()
	)
	_hud.walk_speed_changed.connect(func(v: float):
		_cycle.set_target_walk_speed(v)
		_sync_hud()
	)
	_hud.exploded_changed.connect(func(v: float): set_exploded(v))
	_hud.cutaway_toggled.connect(func(on: bool): set_cutaway(on))
	_hud.fold_deck_toggled.connect(func(on: bool): set_deck_folded(on, false))
	_hud.envelope_toggled.connect(func(on: bool): set_envelope_visible(on))
	_hud.airflow_toggled.connect(func(on: bool):
		_airflow.set_airflow_visible(on)
		_fluid.set_fluids_visible(on)
	)
	_hud.fault_toggled.connect(func(fkey: String, on: bool):
		_cycle.set_fault(fkey, on)
		_sync_hud()
	)
	_hud.showroom_toggled.connect(func(on: bool): set_showroom_mode(on))
	_hud.test_rig_toggled.connect(func(on: bool): _toggle_test_rig(on))
	_hud.test_rig_layout_selected.connect(func(mode: String): set_test_rig_mode(true, mode, false))
	_hud.rig_fixture_selected.connect(select_inspected_fixture)
	_hud.rig_travel_changed.connect(_set_rig_travel)
	_hud.gauge_mode_selected.connect(func(mode: String):
		_test_rig.set_gauge_mode(mode)
		_sync_gauge_view()
	)
	_hud.gauge_progress_changed.connect(func(progress: int):
		_test_rig.set_gauge_progress(progress)
		_sync_inspector_hud()
	)
	_hud.opening_selected.connect(func(kind: String, index: int, blade: int):
		_test_rig.select_opening(kind, index, blade)
		_sync_gauge_view()
	)
	_hud.rig_pose_selected.connect(func(pose: String):
		_test_rig.set_pose(pose)
		_sync_inspector_hud()
	)
	_hud.rig_protocol_selected.connect(func(index: int):
		_test_rig.set_protocol(index)
		inspected_fixture_name = ""
		_sync_gauge_view()
	)
	_hud.rig_zone_selected.connect(func(mode: String):
		_test_rig.set_zone_mode(mode)
		_sync_gauge_view()
	)
	_hud.build_guide_toggled.connect(func(on: bool): set_build_guide_mode(on, false))
	_hud.build_guide_stepped.connect(func(delta: int): step_build_guide_stage(delta))
	_hud.build_guide_machine_selected.connect(func(mid: String): select_machine(mid, false))
	_hud.print_kit_toggled.connect(func(on: bool): set_print_kit_mode(on, false))
	_hud.hil_console_toggled.connect(func(on: bool): set_hil_console_mode(on, -1, false))
	_hud.hil_scenario_selected.connect(func(idx: int): select_hil_scenario(idx, false))
	_hud.hil_scenario_stepped.connect(func(delta: int): step_hil_scenario(delta))
	_hud.hil_play_toggled.connect(func(on: bool): set_hil_playing(on))
	_hud.hil_progress_changed.connect(func(v: float): set_hil_progress(v))
	_hud.inspector_cleared.connect(func():
		if print_kit_mode:
			select_inspected_printable("")
		elif test_rig_mode:
			select_inspected_fixture("")
		else:
			select_inspected_part("")
	)
	_hud.camera_reset_requested.connect(func(): _reset_camera(false))
	_camera_rig.clicked_screen_pos.connect(_on_viewport_clicked)


func _reset_camera(snap: bool) -> void:
	if hil_console_mode and _rigs[active_machine_id].hil_shutter_visible():
		_camera_rig.focus_shutter(snap)
	elif print_kit_mode:
		_camera_rig.focus_printable_kit(snap)
	elif build_guide_mode:
		var fp: Array = machines_by_id[active_machine_id]["deployed_footprint_mm"]
		_camera_rig.focus_build_guide(float(fp[2]) * 0.001, snap)
	elif test_rig_mode and _test_rig.approaching():
		_camera_rig.focus_gauge(_test_rig.gauge_focus(), snap, _test_rig.depth_active(), _test_rig.guard_active())
	elif test_rig_mode:
		_camera_rig.focus_test_rig(test_rig_layout == "standalone", snap, active_machine_id in ["d03", "d04"])
	elif showroom_mode:
		_camera_rig.focus_showroom(snap)
	else:
		var fp: Array = machines_by_id[active_machine_id]["deployed_footprint_mm"]
		_camera_rig.focus_single(float(fp[2]) * 0.001, snap)


func _setup_studio_environment() -> void:
	var env := Environment.new()
	var sky := Sky.new()
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.11, 0.16, 0.24)
	sky_mat.sky_horizon_color = Color(0.24, 0.30, 0.38)
	sky_mat.ground_bottom_color = Color(0.08, 0.10, 0.14)
	sky_mat.ground_horizon_color = Color(0.18, 0.22, 0.28)
	sky.sky_material = sky_mat
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.72

	var we := get_node("WorldEnvironment") as WorldEnvironment
	we.environment = env

	var key := get_node("KeyLight") as DirectionalLight3D
	key.rotation_degrees = Vector3(-42.0, 34.0, 0.0)
	key.light_energy = 1.35
	key.shadow_enabled = true

	var fill := get_node("FillLight") as DirectionalLight3D
	fill.rotation_degrees = Vector3(-25.0, -135.0, 0.0)
	fill.light_energy = 0.55
	fill.light_color = Color(0.84, 0.92, 1.0)

	var floor_mi := MeshInstance3D.new()
	floor_mi.name = "StudioFloor"
	var plane := PlaneMesh.new()
	plane.size = Vector2(18.0, 14.0)
	floor_mi.mesh = plane
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color(0.14, 0.17, 0.21, 1.0)
	fmat.roughness = 0.82
	floor_mi.material_override = fmat
	add_child(floor_mi)

	var grid_mi := MeshInstance3D.new()
	grid_mi.name = "FloorGrid"
	var im := ImmediateMesh.new()
	var gmat := StandardMaterial3D.new()
	gmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	gmat.albedo_color = Color(0.24, 0.30, 0.38, 0.70)
	gmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	im.surface_begin(Mesh.PRIMITIVE_LINES, gmat)
	for x in range(-8, 9):
		im.surface_add_vertex(Vector3(float(x), 0.002, -6.0))
		im.surface_add_vertex(Vector3(float(x), 0.002, 6.0))
	for z in range(-6, 7):
		im.surface_add_vertex(Vector3(-8.0, 0.002, float(z)))
		im.surface_add_vertex(Vector3(8.0, 0.002, float(z)))
	im.surface_end()
	grid_mi.mesh = im
	add_child(grid_mi)


func _is_static_mode() -> bool:
	return test_rig_mode or build_guide_mode or print_kit_mode or hil_console_mode


func _enter_static_cycle_pause() -> void:
	if not _has_saved_live_cycle:
		_has_saved_live_cycle = true
		_saved_auto_cycle = _cycle.auto_cycle
		_saved_phase = _cycle.phase
		_saved_faults = _cycle.faults.duplicate()
	_cycle.set_auto_cycle(false)
	for fkey in _cycle.faults.keys():
		_cycle.set_fault(fkey, false)
	_cycle.request_phase("IDLE")
	_cycle.dog_present = false


func _restore_live_cycle_if_needed() -> void:
	if _is_static_mode() or not _has_saved_live_cycle:
		return
	_has_saved_live_cycle = false
	for fkey in _saved_faults.keys():
		_cycle.set_fault(fkey, bool(_saved_faults[fkey]))
	var target_phase: String = _saved_phase
	if target_phase.is_empty() or target_phase == "FAULT_STOP":
		target_phase = "WALK" if _saved_auto_cycle else "IDLE"
	_cycle.request_phase(target_phase)
	_cycle.set_auto_cycle(_saved_auto_cycle)


func _clear_all_build_guide_rigs() -> void:
	for r in _rigs.values():
		(r as MachineRigScript).set_build_guide_stage(false, [], [])


func _active_build_guide_stages() -> Array:
	var mdata: Dictionary = machines_by_id.get(active_machine_id, {})
	var bg: Dictionary = mdata.get("build_guide", {})
	return bg.get("stages", [])


func _apply_build_guide_stage() -> void:
	_clear_all_build_guide_rigs()
	if not build_guide_mode:
		return
	var stages := _active_build_guide_stages()
	if stages.is_empty():
		build_guide_mode = false
		return
	build_guide_stage_index = clampi(build_guide_stage_index, 0, stages.size() - 1)
	var stg: Dictionary = stages[build_guide_stage_index]
	var rig: MachineRigScript = _rigs[active_machine_id]
	rig.set_build_guide_stage(
		true,
		stg.get("active_parts", []),
		stg.get("completed_parts", [])
	)


func _clear_all_hil_rigs() -> void:
	_hil_bound_scenario_id = ""
	for r in _rigs.values():
		var rig: MachineRigScript = r
		rig.set_hil_highlight_parts(false, [])
		rig.set_fold_angle_direct(0.0)
		rig.set_gate_angle_direct(0.0)
		rig.set_louver_angle_direct(10.0)


func _active_hil_scenario() -> Dictionary:
	if _hil_scenarios.is_empty():
		return {}
	hil_scenario_index = clampi(hil_scenario_index, 0, _hil_scenarios.size() - 1)
	return _hil_scenarios[hil_scenario_index]


func _update_hil_kinematics() -> void:
	if not hil_console_mode or _hil_scenarios.is_empty():
		return
	var sc := _active_hil_scenario()
	if _hud != null and _hud._hil_panel != null:
		_hud._hil_panel.set_scenario(sc, hil_progress)
	var interp: Dictionary = _hud._hil_panel.get_interpolated_sample() if (_hud != null and _hud._hil_panel != null) else {}
	var rig: MachineRigScript = _rigs[active_machine_id]
	if interp.has("fold_angle_deg"):
		rig.set_fold_angle_direct(float(interp["fold_angle_deg"]) / 88.0)
	if interp.has("drum_deg"):
		rig.set_gate_angle_direct(float(interp["drum_deg"]))
	if interp.has("shutter_pct"):
		rig.set_hil_shutter(float(interp["shutter_pct"]), float(interp.get("hood_v", 0.0)) > 0.0)
	if interp.has("louver_deg"):
		rig.set_louver_angle_direct(float(interp["louver_deg"]))


func _apply_hil_state(snap_camera: bool = false) -> void:
	if not hil_console_mode or _hil_scenarios.is_empty():
		_hil_bound_scenario_id = ""
		_clear_all_hil_rigs()
		return
	var sc := _active_hil_scenario()
	var sid: String = str(sc.get("scenario_id", ""))
	if sid != _hil_bound_scenario_id:
		_clear_all_hil_rigs()
		var target_mid: String = str(sc.get("machine_id", "d02"))
		if machines_by_id.has(target_mid) and active_machine_id != target_mid:
			active_machine_id = target_mid
			_cycle.configure_machine(machines_by_id[target_mid])
		var rig: MachineRigScript = _rigs[active_machine_id]
		rig.set_hil_highlight_parts(true, sc.get("highlight_parts", []))
		_hil_bound_scenario_id = sid
		hil_material_refresh_count += 1
		_apply_layout()
	_update_hil_kinematics()
	if snap_camera:
		_reset_camera(true)


func set_hil_console_mode(enabled: bool, scenario_idx: int = -1, snap_camera: bool = false) -> void:
	if enabled and _hil_scenarios.is_empty():
		return
	var was_hil: bool = hil_console_mode
	hil_console_mode = enabled
	if hil_console_mode:
		if not was_hil:
			_saved_hil_machine_id = active_machine_id
		_clear_deck_fold(true)
		showroom_mode = false
		test_rig_mode = false
		build_guide_mode = false
		print_kit_mode = false
		_clear_all_build_guide_rigs()
		inspected_part_name = ""
		inspected_fixture_name = ""
		inspected_printable_name = ""
		for r in _rigs.values():
			(r as MachineRigScript).set_selected_part("")
		if _test_rig != null:
			_test_rig.set_selected_fixture("")
		if _printable_kit != null:
			_printable_kit.set_selected_part("")
		exploded_amount = 0.0
		for r in _rigs.values():
			(r as MachineRigScript).set_exploded(0.0)
		_enter_static_cycle_pause()
		if scenario_idx >= 0:
			hil_scenario_index = clampi(scenario_idx, 0, _hil_scenarios.size() - 1)
		elif _active_hil_scenario().get("machine_id") != active_machine_id:
			for i in range(_hil_scenarios.size()):
				if _hil_scenarios[i]["machine_id"] == active_machine_id:
					hil_scenario_index = i
					break
		_hil_bound_scenario_id = ""
		hil_playing = false
		_apply_hil_state(snap_camera)
		if not snap_camera:
			_reset_camera(false)
	else:
		hil_playing = false
		_hil_bound_scenario_id = ""
		_clear_all_hil_rigs()
		if not _saved_hil_machine_id.is_empty() and machines_by_id.has(_saved_hil_machine_id):
			active_machine_id = _saved_hil_machine_id
			_cycle.configure_machine(machines_by_id[active_machine_id])
		_saved_hil_machine_id = ""
		_restore_live_cycle_if_needed()
		_apply_layout()
		_reset_camera(snap_camera)
	_sync_hud()


func select_hil_scenario(idx: int, snap_camera: bool = false) -> void:
	if _hil_scenarios.is_empty():
		return
	hil_scenario_index = clampi(idx, 0, _hil_scenarios.size() - 1)
	if hil_console_mode:
		_apply_hil_state(snap_camera)
		if not snap_camera:
			_reset_camera(false)
	_sync_hud()


func step_hil_scenario(delta: int) -> void:
	if not hil_console_mode or _hil_scenarios.is_empty():
		return
	select_hil_scenario(hil_scenario_index + delta, false)


func set_hil_progress(prog: float) -> void:
	if is_nan(prog) or is_inf(prog):
		prog = 0.0
	hil_progress = clampf(prog, 0.0, 1.0)
	if hil_console_mode:
		_update_hil_kinematics()
	_sync_hud()


func set_hil_playing(playing: bool) -> void:
	hil_playing = playing and hil_console_mode
	_sync_hud()


func _active_machine_is_foldable() -> bool:
	var mdata: Dictionary = machines_by_id.get(active_machine_id, {})
	var sim_t: Dictionary = mdata.get("sim_tuning", {})
	return bool(sim_t.get("foldable_deck", false))


func _clear_deck_fold(snap: bool = true) -> void:
	deck_folded = false
	if _cycle != null:
		_cycle.set_fault("deck_stowed", false)
	for r in _rigs.values():
		(r as MachineRigScript).set_deck_folded(false, snap)


func set_deck_folded(enabled: bool, snap: bool = false) -> void:
	if enabled and (not _active_machine_is_foldable() or _is_static_mode() or showroom_mode):
		return
	deck_folded = enabled
	if deck_folded and exploded_amount > 0.0:
		exploded_amount = 0.0
		for r in _rigs.values():
			(r as MachineRigScript).set_exploded(0.0)
	_cycle.set_fault("deck_stowed", deck_folded)
	if _rigs.has(active_machine_id):
		(_rigs[active_machine_id] as MachineRigScript).set_deck_folded(deck_folded, snap)
	_sync_hud()


func select_machine(mid: String, snap_camera: bool = false) -> void:
	if not machines_by_id.has(mid):
		return
	active_machine_id = mid
	_clear_deck_fold(true)
	inspected_part_name = ""
	for r in _rigs.values():
		(r as MachineRigScript).set_selected_part("")
	_cycle.configure_machine(machines_by_id[mid])
	if build_guide_mode:
		if _active_build_guide_stages().is_empty():
			build_guide_mode = false
			_clear_all_build_guide_rigs()
			_restore_live_cycle_if_needed()
		else:
			build_guide_stage_index = 0
			_enter_static_cycle_pause()
			_apply_build_guide_stage()
	elif not _is_static_mode():
		_restore_live_cycle_if_needed()
	_apply_layout()
	var active_rig: MachineRigScript = _rigs[active_machine_id]
	_airflow.set_origin(active_rig.position + active_rig.get_odor_origin_local())
	if build_guide_mode:
		_reset_camera(snap_camera)
	elif not showroom_mode and not test_rig_mode and not print_kit_mode:
		var fp: Array = machines_by_id[mid]["deployed_footprint_mm"]
		_camera_rig.focus_single(float(fp[2]) * 0.001, snap_camera)
	_sync_hud()


func set_showroom_mode(enabled: bool, snap_camera: bool = false) -> void:
	showroom_mode = enabled
	if enabled:
		_clear_deck_fold(true)
		test_rig_mode = false
		build_guide_mode = false
		print_kit_mode = false
		hil_console_mode = false
		hil_playing = false
		_clear_all_build_guide_rigs()
		_clear_all_hil_rigs()
		inspected_part_name = ""
		inspected_fixture_name = ""
		inspected_printable_name = ""
		for r in _rigs.values():
			(r as MachineRigScript).set_selected_part("")
		if _test_rig != null:
			_test_rig.set_selected_fixture("")
		if _printable_kit != null:
			_printable_kit.set_selected_part("")
		_restore_live_cycle_if_needed()
	_apply_layout()
	_reset_camera(snap_camera)
	_sync_hud()


func _sync_gauge_view() -> void:
	var rig: MachineRigScript = _rigs[active_machine_id]
	var closeup := test_rig_mode and _test_rig.approaching()
	var change_view := closeup != rig.belt_isolated or _test_rig.depth_active() != rig.slot_section_active()
	change_view = change_view or _test_rig.guard_active() != rig.guard_visible
	rig.isolate_belt(closeup, _test_rig.opening)
	if change_view:
		_reset_camera(false)
	elif closeup:
		_camera_rig.track_gauge(_test_rig.gauge_focus())
	_sync_inspector_hud()


func _set_rig_travel(step: int) -> void:
	if test_rig_mode and test_rig_layout != "standalone":
		_test_rig.set_travel(step)
		_sync_inspector_hud()


func _step_rig(delta: int) -> void:
	if _test_rig.opening.is_empty():
		_set_rig_travel(_test_rig.pose.get("step", 0) + delta)
	else:
		_test_rig.step_opening(delta)
		_sync_gauge_view()


func _toggle_test_rig(enabled: bool) -> void:
	var layout := active_machine_id + "_overlay" if _test_rig.has_overlay(active_machine_id) else "standalone"
	set_test_rig_mode(enabled, layout)


func set_test_rig_mode(enabled: bool, layout: String = "standalone", snap_camera: bool = false) -> void:
	var previous_protocol := _test_rig.protocol_index if test_rig_mode else -1
	test_rig_mode = enabled
	if test_rig_mode:
		_test_rig.set_layout_mode(layout)
		test_rig_layout = _test_rig.layout_mode
		inspected_fixture_name = ""
		_clear_deck_fold(true)
		showroom_mode = false
		build_guide_mode = false
		print_kit_mode = false
		hil_console_mode = false
		hil_playing = false
		_clear_all_build_guide_rigs()
		_clear_all_hil_rigs()
		inspected_part_name = ""
		inspected_printable_name = ""
		for r in _rigs.values():
			(r as MachineRigScript).set_selected_part("")
		if _printable_kit != null:
			_printable_kit.set_selected_part("")
		var host := _test_rig.host_id()
		if not host.is_empty():
			if active_machine_id != host:
				active_machine_id = host
				_cycle.configure_machine(machines_by_id[host])
			_test_rig.set_protocol(previous_protocol if previous_protocol >= 0 else 5)
			set_exploded(0.0)
		_enter_static_cycle_pause()
	else:
		inspected_fixture_name = ""
		_test_rig.set_selected_fixture("")
		_restore_live_cycle_if_needed()
	_apply_layout()
	_reset_camera(snap_camera)
	_sync_hud()


func set_build_guide_mode(enabled: bool, snap_camera: bool = false) -> void:
	build_guide_mode = enabled
	if build_guide_mode:
		_clear_deck_fold(true)
		showroom_mode = false
		test_rig_mode = false
		print_kit_mode = false
		hil_console_mode = false
		hil_playing = false
		_clear_all_hil_rigs()
		inspected_part_name = ""
		inspected_fixture_name = ""
		inspected_printable_name = ""
		for r in _rigs.values():
			(r as MachineRigScript).set_selected_part("")
		if _test_rig != null:
			_test_rig.set_selected_fixture("")
		if _printable_kit != null:
			_printable_kit.set_selected_part("")
		if _active_build_guide_stages().is_empty():
			active_machine_id = "d02"
			_cycle.configure_machine(machines_by_id["d02"])
		exploded_amount = 0.0
		for r in _rigs.values():
			(r as MachineRigScript).set_exploded(0.0)
		_enter_static_cycle_pause()
		build_guide_stage_index = 0
		_apply_build_guide_stage()
	else:
		_clear_all_build_guide_rigs()
		_restore_live_cycle_if_needed()
	_apply_layout()
	_reset_camera(snap_camera)
	_sync_hud()


func step_build_guide_stage(delta: int) -> void:
	if not build_guide_mode:
		return
	var stages := _active_build_guide_stages()
	if stages.is_empty():
		return
	build_guide_stage_index = clampi(build_guide_stage_index + delta, 0, stages.size() - 1)
	_apply_build_guide_stage()
	_sync_hud()


func set_print_kit_mode(enabled: bool, snap_camera: bool = false) -> void:
	print_kit_mode = enabled
	if print_kit_mode:
		_clear_deck_fold(true)
		showroom_mode = false
		test_rig_mode = false
		build_guide_mode = false
		hil_console_mode = false
		hil_playing = false
		_clear_all_build_guide_rigs()
		_clear_all_hil_rigs()
		inspected_part_name = ""
		inspected_fixture_name = ""
		for r in _rigs.values():
			(r as MachineRigScript).set_selected_part("")
		if _test_rig != null:
			_test_rig.set_selected_fixture("")
		_enter_static_cycle_pause()
		if _printable_kit != null:
			_printable_kit.set_exploded(exploded_amount)
	else:
		inspected_printable_name = ""
		if _printable_kit != null:
			_printable_kit.set_selected_part("")
		_restore_live_cycle_if_needed()
	_apply_layout()
	_reset_camera(snap_camera)
	_sync_hud()


func select_inspected_printable(part_name: String) -> void:
	if _printable_kit == null:
		return
	_printable_kit.set_selected_part(part_name)
	inspected_printable_name = _printable_kit.selected_part_name
	_sync_inspector_hud()


func select_inspected_part(part_name: String) -> void:
	if not _rigs.has(active_machine_id):
		return
	var rig: MachineRigScript = _rigs[active_machine_id]
	inspected_part_name = part_name if rig.has_part(part_name) else ""
	rig.set_selected_part(inspected_part_name)
	_sync_inspector_hud()


func select_inspected_fixture(fixture_name: String) -> void:
	_test_rig.set_selected_fixture(fixture_name)
	inspected_fixture_name = _test_rig.selected_fixture_name
	_sync_gauge_view()


func set_dog_size(size_id: String) -> void:
	active_dog_size = size_id
	for rig in _rigs.values():
		(rig as MachineRigScript).set_dog_size(size_id)
	_sync_hud()


func set_exploded(amount: float) -> void:
	if test_rig_mode and test_rig_layout != "standalone":
		amount = 0.0
	if deck_folded or build_guide_mode or hil_console_mode:
		exploded_amount = 0.0
		for rig in _rigs.values():
			(rig as MachineRigScript).set_exploded(0.0)
		_sync_hud()
		return
	exploded_amount = clampf(amount, 0.0, 1.0)
	for rig in _rigs.values():
		(rig as MachineRigScript).set_exploded(exploded_amount)
	if _test_rig != null:
		_test_rig.set_exploded(exploded_amount)
	if _printable_kit != null:
		_printable_kit.set_exploded(exploded_amount)
	_sync_hud()


func set_cutaway(enabled: bool) -> void:
	if print_kit_mode:
		return
	cutaway_enabled = enabled
	for rig in _rigs.values():
		(rig as MachineRigScript).set_cutaway(cutaway_enabled)
	_sync_hud()


func set_envelope_visible(enabled: bool) -> void:
	envelope_visible = enabled
	_apply_layout()


func _apply_layout() -> void:
	if _test_rig != null:
		_test_rig.visible = test_rig_mode
	if _printable_kit != null:
		_printable_kit.visible = print_kit_mode

	for i in range(machine_order.size()):
		var mid: String = machine_order[i]
		var rig: MachineRigScript = _rigs[mid]
		var closeup := test_rig_mode and mid == active_machine_id and _test_rig.approaching()
		rig.isolate_belt(closeup, _test_rig.opening if closeup else {})
		if print_kit_mode:
			rig.visible = false
			rig.set_plaque_visible(false)
			rig.set_envelope_visible(false)
			rig.set_dog_hidden_for_test_rig(false)
		elif build_guide_mode or hil_console_mode:
			rig.visible = (mid == active_machine_id)
			rig.position = Vector3.ZERO
			rig.set_plaque_visible(false)
			rig.set_envelope_visible(false)
			rig.set_dog_hidden_for_test_rig(false)
		elif test_rig_mode:
			var show_this_host: bool = mid == _test_rig.host_id()
			rig.visible = show_this_host
			rig.position = Vector3.ZERO
			rig.set_plaque_visible(false)
			rig.set_envelope_visible(false)
			rig.set_dog_hidden_for_test_rig(show_this_host)
		elif showroom_mode:
			rig.visible = true
			rig.position = SHOWROOM_GRID_POSITIONS[i]
			rig.set_plaque_visible(true)
			rig.set_envelope_visible(false)
			rig.set_dog_hidden_for_test_rig(false)
		else:
			rig.visible = (mid == active_machine_id)
			rig.position = Vector3.ZERO
			rig.set_plaque_visible(false)
			rig.set_envelope_visible(envelope_visible)
			rig.set_dog_hidden_for_test_rig(false)

	var active_sim_fx: bool = (not showroom_mode) and (not test_rig_mode) and (not build_guide_mode) and (not print_kit_mode) and (not hil_console_mode)
	_airflow.visible = active_sim_fx and _airflow._enabled
	_fluid.visible = active_sim_fx and _fluid._enabled


func _on_viewport_clicked(screen_pos: Vector2) -> void:
	var cam := _camera_rig.get_camera()
	if cam == null:
		return
	var origin := cam.project_ray_origin(screen_pos)
	var dir := cam.project_ray_normal(screen_pos)
	if print_kit_mode:
		var picked_pk := _printable_kit.pick_part_by_ray(origin, dir)
		select_inspected_printable(picked_pk)
	elif test_rig_mode:
		var picked_fix := _test_rig.pick_fixture_by_ray(origin, dir)
		select_inspected_fixture(picked_fix)
	elif showroom_mode:
		var picked_m := pick_showroom_machine_by_ray(origin, dir)
		if not picked_m.is_empty():
			set_showroom_mode(false)
			select_machine(picked_m, false)
	elif not build_guide_mode and not hil_console_mode:
		var active_rig: MachineRigScript = _rigs[active_machine_id]
		var picked_p := active_rig.pick_part_by_ray(origin, dir)
		select_inspected_part(picked_p)


func pick_showroom_machine_by_ray(ray_origin: Vector3, ray_dir: Vector3) -> String:
	var best_id := ""
	var best_dist := INF
	var seg_end := ray_origin + ray_dir.normalized() * 60.0
	for mid in machine_order:
		var rig: MachineRigScript = _rigs[mid]
		if not rig.visible:
			continue
		var aabb := rig.get_showroom_aabb_world()
		var hit = aabb.intersects_segment(ray_origin, seg_end)
		if hit != null:
			var d: float = ray_origin.distance_to(hit as Vector3)
			if d < best_dist:
				best_dist = d
				best_id = mid
	return best_id


func _sync_inspector_hud() -> void:
	if _hud == null:
		return
	if hil_console_mode:
		_hud.update_inspector_hil(_active_hil_scenario(), hil_progress, hil_scenario_index, _hil_scenarios.size())
	elif print_kit_mode:
		var pkit_meta: Dictionary = catalog.get("printable_kit", {})
		var pinfo: Dictionary = _printable_kit.get_part_info(inspected_printable_name)
		_hud.update_inspector_printable_part(pinfo, pkit_meta)
	elif build_guide_mode:
		var mdata: Dictionary = machines_by_id.get(active_machine_id, {})
		var bg_meta: Dictionary = mdata.get("build_guide", {})
		var stages: Array = bg_meta.get("stages", [])
		var stg: Dictionary = stages[clampi(build_guide_stage_index, 0, stages.size() - 1)] if not stages.is_empty() else {}
		_hud.update_inspector_build_guide(stg, bg_meta, str(mdata.get("code", "D02")))
	elif test_rig_mode:
		var rig_meta: Dictionary = catalog.get("ctp_test_rig", {})
		var finfo: Dictionary = _test_rig.get_fixture_info(inspected_fixture_name)
		_hud.update_inspector_fixture(finfo, rig_meta, _test_rig.host_id(), _test_rig.pose, _test_rig.protocol_index, _test_rig.opening, _test_rig.zone_mode)
	else:
		var mdata: Dictionary = machines_by_id.get(active_machine_id, {})
		var insp_map: Dictionary = mdata.get("part_inspector", {})
		var pinfo: Dictionary = insp_map.get(inspected_part_name, {})
		_hud.update_inspector_part(pinfo, str(mdata.get("code", "D02")))


func _sync_hud() -> void:
	if _hud == null or not _rigs.has(active_machine_id):
		return
	var rig: MachineRigScript = _rigs[active_machine_id]
	var max_spd: float = float(machines_by_id[active_machine_id].get("max_belt_speed_mps", 1.6))
	var bg_total: int = _active_build_guide_stages().size()
	_hud.sync_controls(
		active_machine_id,
		active_dog_size,
		showroom_mode,
		exploded_amount,
		cutaway_enabled,
		_cycle.auto_cycle,
		max_spd,
		_cycle.target_walk_speed_mps,
		_cycle.faults,
		test_rig_mode,
		test_rig_layout,
		build_guide_mode,
		build_guide_stage_index,
		bg_total,
		print_kit_mode,
		deck_folded,
		_active_machine_is_foldable(),
		hil_console_mode,
		hil_scenario_index,
		_hil_scenarios.size(),
		hil_playing,
		hil_progress
	)
	_sync_inspector_hud()
	_hud.update_state(
		machines_by_id[active_machine_id],
		rig.current_dog_fit_info(),
		_cycle,
		showroom_mode,
		test_rig_mode,
		test_rig_layout,
		build_guide_mode,
		print_kit_mode,
		build_guide_stage_index,
		bg_total,
		hil_console_mode,
		_active_hil_scenario(),
		_printable_kit.get_part_count() if _printable_kit != null else 20,
		rig.get_louver_angle_deg()
	)


func _switch_to_single_machine(mid: String, snap_camera: bool = false) -> void:
	if not machines_by_id.has(mid):
		return
	showroom_mode = false
	if test_rig_mode:
		test_rig_mode = false
		inspected_fixture_name = ""
		if _test_rig != null:
			_test_rig.set_selected_fixture("")
	if build_guide_mode:
		build_guide_mode = false
		_clear_all_build_guide_rigs()
	if print_kit_mode:
		print_kit_mode = false
		inspected_printable_name = ""
		if _printable_kit != null:
			_printable_kit.set_selected_part("")
	if hil_console_mode:
		hil_console_mode = false
		hil_playing = false
		_clear_all_hil_rigs()
	select_machine(mid, snap_camera)


func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey):
		return
	var ek := event as InputEventKey
	if not ek.pressed or ek.echo:
		return
	match ek.keycode:
		KEY_1:
			_switch_to_single_machine("d01")
		KEY_2:
			_switch_to_single_machine("d02")
		KEY_3:
			_switch_to_single_machine("d03")
		KEY_4:
			_switch_to_single_machine("d04")
		KEY_5:
			_switch_to_single_machine("d05")
		KEY_6:
			_switch_to_single_machine("d06")
		KEY_TAB:
			set_showroom_mode(not showroom_mode)
		KEY_T:
			_toggle_test_rig(not test_rig_mode)
		KEY_B:
			set_build_guide_mode(not build_guide_mode, false)
		KEY_P:
			set_print_kit_mode(not print_kit_mode, false)
		KEY_H:
			set_hil_console_mode(not hil_console_mode, -1, false)
		KEY_BRACKETLEFT:
			if hil_console_mode:
				step_hil_scenario(-1)
			elif build_guide_mode:
				step_build_guide_stage(-1)
			elif test_rig_mode:
				_step_rig(-1)
		KEY_BRACKETRIGHT:
			if hil_console_mode:
				step_hil_scenario(1)
			elif build_guide_mode:
				step_build_guide_stage(1)
			elif test_rig_mode:
				_step_rig(1)
		KEY_ESCAPE:
			if hil_console_mode:
				set_hil_console_mode(false, -1, false)
			elif print_kit_mode:
				select_inspected_printable("")
			elif build_guide_mode:
				set_build_guide_mode(false, false)
			elif test_rig_mode:
				select_inspected_fixture("")
			else:
				select_inspected_part("")
		KEY_SPACE:
			if hil_console_mode:
				set_hil_playing(not hil_playing)
			elif not test_rig_mode and not build_guide_mode and not print_kit_mode:
				_cycle.set_auto_cycle(not _cycle.auto_cycle)
				_sync_hud()
		KEY_E:
			if not deck_folded and not build_guide_mode and not hil_console_mode:
				set_exploded(0.0 if exploded_amount > 0.1 else 0.75)
		KEY_X:
			if not print_kit_mode:
				set_cutaway(not cutaway_enabled)
		KEY_F:
			if _active_machine_is_foldable() and not _is_static_mode() and not showroom_mode:
				set_deck_folded(not deck_folded, false)
		KEY_R:
			_reset_camera(false)


func _process(dt: float) -> void:
	if _cycle == null or not _rigs.has(active_machine_id):
		return
	var active_rig: MachineRigScript = _rigs[active_machine_id]
	var static_mode: bool = _is_static_mode()
	if hil_console_mode and hil_playing:
		hil_progress = fmod(hil_progress + dt * 0.24, 1.0)
		_update_hil_kinematics()
		_sync_hud()
		return
	if not static_mode:
		_cycle.step(dt)
	if showroom_mode:
		for rig in _rigs.values():
			(rig as MachineRigScript).apply_cycle_state(_cycle, dt)
	elif not static_mode:
		active_rig.apply_cycle_state(_cycle, dt)
		_airflow.set_origin(active_rig.position + active_rig.get_odor_origin_local())
		_airflow.update_flow(_cycle, dt)
		var elec: bool = bool(machines_by_id[active_machine_id].get("electronics_required", true))
		_fluid.update_fluids(
			_cycle,
			dt,
			active_rig.get_wash_bar_world_pos(),
			active_rig.get_potty_zone_world_pos(),
			elec
		)
	_hud.update_state(
		machines_by_id[active_machine_id],
		active_rig.current_dog_fit_info(),
		_cycle,
		showroom_mode,
		test_rig_mode,
		test_rig_layout,
		build_guide_mode,
		print_kit_mode,
		build_guide_stage_index,
		_active_build_guide_stages().size(),
		hil_console_mode,
		_active_hil_scenario(),
		_printable_kit.get_part_count() if _printable_kit != null else 20,
		active_rig.get_louver_angle_deg()
	)
