class_name FluidVisualizer
extends Node3D
## Pooled software-GL-safe visualizer for warm-rinse spray jets, air-knife dry streaks,
## and potty/waste-capture drainage cues. Immediately halts all spray & capture particles
## whenever CycleController.interlock_blocked or power_loss cuts hardware actuation.

const CycleControllerScript := preload("res://scripts/cycle_controller.gd")

const WASH_DROP_COUNT := 24
const AIRKNIFE_COUNT := 10
const DRAIN_DROP_COUNT := 12

var active_wash_count: int = 0
var active_drain_count: int = 0

var _wash_nodes: Array[MeshInstance3D] = []
var _wash_phases: Array[float] = []
var _air_nodes: Array[MeshInstance3D] = []
var _air_phases: Array[float] = []
var _drain_nodes: Array[MeshInstance3D] = []
var _drain_phases: Array[float] = []
var _enabled: bool = true


func _init() -> void:
	var mat_spray := StandardMaterial3D.new()
	mat_spray.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_spray.albedo_color = Color(0.28, 0.86, 1.0, 0.82)
	mat_spray.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var mat_air := StandardMaterial3D.new()
	mat_air.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_air.albedo_color = Color(0.76, 0.94, 1.0, 0.52)
	mat_air.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var mat_drain := StandardMaterial3D.new()
	mat_drain.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat_drain.albedo_color = Color(0.95, 0.78, 0.24, 0.76)
	mat_drain.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var drop_mesh := SphereMesh.new()
	drop_mesh.radius = 0.014
	drop_mesh.height = 0.030
	drop_mesh.radial_segments = 6
	drop_mesh.rings = 4

	var streak_mesh := BoxMesh.new()
	streak_mesh.size = Vector3(0.11, 0.010, 0.026)

	for i in range(WASH_DROP_COUNT):
		var mi := MeshInstance3D.new()
		mi.mesh = drop_mesh
		mi.material_override = mat_spray
		mi.visible = false
		add_child(mi)
		_wash_nodes.append(mi)
		_wash_phases.append(float(i) / float(WASH_DROP_COUNT))

	for i in range(AIRKNIFE_COUNT):
		var mi2 := MeshInstance3D.new()
		mi2.mesh = streak_mesh
		mi2.material_override = mat_air
		mi2.visible = false
		add_child(mi2)
		_air_nodes.append(mi2)
		_air_phases.append(float(i) / float(AIRKNIFE_COUNT))

	for i in range(DRAIN_DROP_COUNT):
		var mi3 := MeshInstance3D.new()
		mi3.mesh = drop_mesh
		mi3.material_override = mat_drain
		mi3.visible = false
		add_child(mi3)
		_drain_nodes.append(mi3)
		_drain_phases.append(float(i) / float(DRAIN_DROP_COUNT))


func set_fluids_visible(show_fluids: bool) -> void:
	_enabled = show_fluids
	visible = show_fluids
	if not show_fluids:
		_hide_all()


func update_fluids(
	ctrl: CycleControllerScript,
	dt: float,
	wash_bar_world: Vector3,
	potty_zone_world: Vector3,
	electronics_req: bool,
) -> void:
	active_wash_count = 0
	active_drain_count = 0
	if not _enabled:
		_hide_all()
		return

	var spraying: bool = ctrl.wash_active and (not ctrl.interlock_blocked) and ctrl.phase == "WASH_AND_DRY"
	var draining: bool = (not ctrl.interlock_blocked) and (ctrl.phase == "POTTY_PAUSE" or ctrl.phase == "WASTE_CAPTURE")

	# 1. Warm-rinse spray jets & sump droplets (0 W D05 uses gentle gravity manual rinse drips only)
	for i in range(WASH_DROP_COUNT):
		var mi := _wash_nodes[i]
		if not spraying or (not electronics_req and (i % 3 != 0)):
			mi.visible = false
			continue
		_wash_phases[i] = fmod(_wash_phases[i] + dt * (1.85 if electronics_req else 0.95), 1.0)
		var t: float = _wash_phases[i]
		var z_span: float = (float(i % 6) / 5.0 - 0.5) * 0.44
		var x_arc: float = sin(float(i) * 1.7) * 0.065 * t
		var y_drop: float = (0.095 * sin(t * PI) - 0.11 * t * t) if electronics_req else (-0.11 * t * t)
		mi.position = wash_bar_world + Vector3(x_arc, y_drop, z_span)
		mi.scale = Vector3.ONE * (0.75 + 0.45 * (1.0 - t))
		mi.visible = true
		active_wash_count += 1

	# 2. Horizontal air-knife dry shimmer (powered washdown units only)
	for i in range(AIRKNIFE_COUNT):
		var mi2 := _air_nodes[i]
		if not (spraying and electronics_req):
			mi2.visible = false
			continue
		_air_phases[i] = fmod(_air_phases[i] + dt * 2.2, 1.0)
		var t2: float = _air_phases[i]
		var z_off: float = (float(i) / float(AIRKNIFE_COUNT - 1) - 0.5) * 0.44
		mi2.position = wash_bar_world + Vector3(-0.04 - t2 * 0.18, 0.035 + sin(t2 * PI) * 0.02, z_off)
		mi2.scale = Vector3(1.0 + t2 * 0.5, 1.0, 1.0)
		mi2.visible = true

	# 3. Rear relief grate drainage & sealed waste capture flow cues
	for i in range(DRAIN_DROP_COUNT):
		var mi3 := _drain_nodes[i]
		if not draining:
			mi3.visible = false
			continue
		_drain_phases[i] = fmod(_drain_phases[i] + dt * 1.35, 1.0)
		var t3: float = _drain_phases[i]
		var z_d: float = sin(float(i) * 2.1) * 0.11
		var x_d: float = cos(float(i) * 1.5) * 0.08
		mi3.position = potty_zone_world + Vector3(x_d, -0.02 - t3 * 0.17, z_d)
		mi3.scale = Vector3.ONE * (0.85 - t3 * 0.35)
		mi3.visible = true
		active_drain_count += 1


func _hide_all() -> void:
	active_wash_count = 0
	active_drain_count = 0
	for n in _wash_nodes:
		n.visible = false
	for n in _air_nodes:
		n.visible = false
	for n in _drain_nodes:
		n.visible = false
