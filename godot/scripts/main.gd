class_name MainSimulator
extends Node3D
## Main scene orchestrating the 6 OpenSCAD-built dog walk-and-potty machines,
## live CycleController, AirflowVisualizer, CameraRig, Showroom toggle, and HUD.

const CatalogLoaderScript := preload("res://scripts/catalog_loader.gd")
const MachineRigScript := preload("res://scripts/machine_rig.gd")
const CycleControllerScript := preload("res://scripts/cycle_controller.gd")
const AirflowVisualizerScript := preload("res://scripts/airflow_visualizer.gd")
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
var exploded_amount: float = 0.0
var cutaway_enabled: bool = false
var envelope_visible: bool = true

var _rigs: Dictionary = {}
var _cycle: CycleControllerScript
var _airflow: AirflowVisualizerScript
var _camera_rig: CameraRigScript
var _hud: HUDControllerScript
var _stage: Node3D


func _ready() -> void:
	_setup_studio_environment()
	catalog = CatalogLoaderScript.load_catalog()
	var machines: Array = catalog.get("machines", [])
	var envelopes: Dictionary = catalog.get("dog_envelopes", {})

	_stage = get_node("Stage") as Node3D
	_cycle = get_node("CycleController") as CycleControllerScript
	_airflow = get_node("AirflowVisualizer") as AirflowVisualizerScript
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

	_hud.build_ui(machines)
	_connect_hud()

	select_machine("d02", true)
	_cycle.set_auto_cycle(true)
	_sync_hud()


func _connect_hud() -> void:
	_hud.machine_selected.connect(func(mid: String):
		if showroom_mode:
			set_showroom_mode(false)
		select_machine(mid, false)
	)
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
	_hud.envelope_toggled.connect(func(on: bool): set_envelope_visible(on))
	_hud.airflow_toggled.connect(func(on: bool): _airflow.set_airflow_visible(on))
	_hud.fault_toggled.connect(func(fkey: String, on: bool):
		_cycle.set_fault(fkey, on)
		_sync_hud()
	)
	_hud.showroom_toggled.connect(func(on: bool): set_showroom_mode(on))
	_hud.camera_reset_requested.connect(func():
		if showroom_mode:
			_camera_rig.focus_showroom(false)
		else:
			var fp: Array = machines_by_id[active_machine_id]["deployed_footprint_mm"]
			_camera_rig.focus_single(float(fp[2]) * 0.001, false)
	)
	_camera_rig.clicked_screen_pos.connect(_on_viewport_clicked)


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
	env.ambient_light_energy = 0.70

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

	# Studio floor slab + crisp metric reference grid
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


func select_machine(mid: String, snap_camera: bool = false) -> void:
	if not machines_by_id.has(mid):
		return
	active_machine_id = mid
	_cycle.configure_machine(machines_by_id[mid])
	_apply_layout()
	var active_rig: MachineRigScript = _rigs[active_machine_id]
	_airflow.set_origin(active_rig.position + active_rig.get_odor_origin_local())
	if not showroom_mode:
		var fp: Array = machines_by_id[mid]["deployed_footprint_mm"]
		_camera_rig.focus_single(float(fp[2]) * 0.001, snap_camera)
	_sync_hud()


func set_showroom_mode(enabled: bool, snap_camera: bool = false) -> void:
	showroom_mode = enabled
	_apply_layout()
	if showroom_mode:
		_camera_rig.focus_showroom(snap_camera)
	else:
		var fp: Array = machines_by_id[active_machine_id]["deployed_footprint_mm"]
		_camera_rig.focus_single(float(fp[2]) * 0.001, snap_camera)
	_sync_hud()


func set_dog_size(size_id: String) -> void:
	active_dog_size = size_id
	for rig in _rigs.values():
		(rig as MachineRigScript).set_dog_size(size_id)
	_sync_hud()


func set_exploded(amount: float) -> void:
	exploded_amount = clampf(amount, 0.0, 1.0)
	for rig in _rigs.values():
		(rig as MachineRigScript).set_exploded(exploded_amount)
	_sync_hud()


func set_cutaway(enabled: bool) -> void:
	cutaway_enabled = enabled
	for rig in _rigs.values():
		(rig as MachineRigScript).set_cutaway(cutaway_enabled)
	_sync_hud()


func set_envelope_visible(enabled: bool) -> void:
	envelope_visible = enabled
	for rig in _rigs.values():
		(rig as MachineRigScript).set_envelope_visible(envelope_visible and not showroom_mode)


func _apply_layout() -> void:
	for i in range(machine_order.size()):
		var mid: String = machine_order[i]
		var rig: MachineRigScript = _rigs[mid]
		if showroom_mode:
			rig.visible = true
			rig.position = SHOWROOM_GRID_POSITIONS[i]
			rig.set_plaque_visible(true)
			rig.set_envelope_visible(false)
		else:
			rig.visible = (mid == active_machine_id)
			rig.position = Vector3.ZERO
			rig.set_plaque_visible(false)
			rig.set_envelope_visible(envelope_visible)
	_airflow.visible = (not showroom_mode)


func _on_viewport_clicked(screen_pos: Vector2) -> void:
	if not showroom_mode:
		return
	var cam := _camera_rig.get_camera()
	if cam == null:
		return
	var origin := cam.project_ray_origin(screen_pos)
	var dir := cam.project_ray_normal(screen_pos)
	var picked := pick_showroom_machine_by_ray(origin, dir)
	if not picked.is_empty():
		set_showroom_mode(false)
		select_machine(picked, false)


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


func _sync_hud() -> void:
	if _hud == null or not _rigs.has(active_machine_id):
		return
	var rig: MachineRigScript = _rigs[active_machine_id]
	var max_spd: float = float(machines_by_id[active_machine_id].get("max_belt_speed_mps", 1.6))
	_hud.sync_controls(
		active_machine_id,
		active_dog_size,
		showroom_mode,
		exploded_amount,
		cutaway_enabled,
		_cycle.auto_cycle,
		max_spd,
		_cycle.target_walk_speed_mps,
		_cycle.faults
	)
	_hud.update_state(machines_by_id[active_machine_id], rig.current_dog_fit_info(), _cycle, showroom_mode)


func _unhandled_key_input(event: InputEvent) -> void:
	if not (event is InputEventKey):
		return
	var ek := event as InputEventKey
	if not ek.pressed or ek.echo:
		return
	match ek.keycode:
		KEY_1:
			set_showroom_mode(false)
			select_machine("d01")
		KEY_2:
			set_showroom_mode(false)
			select_machine("d02")
		KEY_3:
			set_showroom_mode(false)
			select_machine("d03")
		KEY_4:
			set_showroom_mode(false)
			select_machine("d04")
		KEY_5:
			set_showroom_mode(false)
			select_machine("d05")
		KEY_6:
			set_showroom_mode(false)
			select_machine("d06")
		KEY_TAB:
			set_showroom_mode(not showroom_mode)
		KEY_SPACE:
			_cycle.set_auto_cycle(not _cycle.auto_cycle)
			_sync_hud()
		KEY_E:
			set_exploded(0.0 if exploded_amount > 0.1 else 0.75)
		KEY_X:
			set_cutaway(not cutaway_enabled)
		KEY_R:
			if showroom_mode:
				_camera_rig.focus_showroom(false)
			else:
				var fp: Array = machines_by_id[active_machine_id]["deployed_footprint_mm"]
				_camera_rig.focus_single(float(fp[2]) * 0.001, false)


func _process(dt: float) -> void:
	if _cycle == null or not _rigs.has(active_machine_id):
		return
	_cycle.step(dt)
	var active_rig: MachineRigScript = _rigs[active_machine_id]
	if showroom_mode:
		for rig in _rigs.values():
			(rig as MachineRigScript).apply_cycle_state(_cycle, dt)
	else:
		active_rig.apply_cycle_state(_cycle, dt)
		_airflow.set_origin(active_rig.position + active_rig.get_odor_origin_local())
		_airflow.update_flow(_cycle, dt)
	_hud.update_state(machines_by_id[active_machine_id], active_rig.current_dog_fit_info(), _cycle, showroom_mode)
