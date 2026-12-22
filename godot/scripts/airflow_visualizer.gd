class_name AirflowVisualizer
extends Node3D
## Visualizes negative-pressure HEPA/carbon odor capture (cyan inward streamlines)
## vs. odor leak plume when the exhaust fan is faulted or off (amber rising particles).

const CycleControllerScript := preload("res://scripts/cycle_controller.gd")

const PARTICLE_COUNT := 28

var _nodes: Array[MeshInstance3D] = []
var _phases: Array[float] = []
var _angles: Array[float] = []
var _mat_capture: StandardMaterial3D
var _mat_leak: StandardMaterial3D
var _origin: Vector3 = Vector3(-0.42, 0.28, 0.0)
var _enabled: bool = true


func _ready() -> void:
	_mat_capture = StandardMaterial3D.new()
	_mat_capture.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat_capture.albedo_color = Color(0.18, 0.84, 0.98, 0.72)
	_mat_capture.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	_mat_leak = StandardMaterial3D.new()
	_mat_leak.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat_leak.albedo_color = Color(0.98, 0.58, 0.14, 0.78)
	_mat_leak.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var sphere := SphereMesh.new()
	sphere.radius = 0.018
	sphere.height = 0.036
	sphere.radial_segments = 8
	sphere.rings = 6

	for i in range(PARTICLE_COUNT):
		var mi := MeshInstance3D.new()
		mi.mesh = sphere
		mi.material_override = _mat_capture
		add_child(mi)
		_nodes.append(mi)
		_phases.append(float(i) / float(PARTICLE_COUNT))
		_angles.append(float(i) * 2.399963)


func set_origin(origin_local: Vector3) -> void:
	_origin = origin_local


func set_airflow_visible(show_flow: bool) -> void:
	_enabled = show_flow
	visible = show_flow


func update_flow(ctrl: CycleControllerScript, dt: float) -> void:
	if not _enabled or _nodes.is_empty():
		return
	var leaking: bool = (not ctrl.fan_running) and (
		ctrl.odor_index_ppm > 4.0 or ctrl.phase in ["POTTY_PAUSE", "WASTE_CAPTURE"]
	)
	var speed: float = 0.85 if ctrl.fan_running else (0.45 if leaking else 0.18)

	for i in range(PARTICLE_COUNT):
		_phases[i] = fmod(_phases[i] + dt * speed, 1.0)
		var t: float = _phases[i]
		var a: float = _angles[i]
		var mi := _nodes[i]

		if leaking:
			# Amber odor plume rising upward into room when negative-pressure fan is off
			mi.material_override = _mat_leak
			var spread: float = 0.06 + t * 0.24
			mi.position = _origin + Vector3(
				cos(a + t * 2.0) * spread,
				t * 0.78,
				sin(a + t * 2.0) * spread
			)
			var s: float = (1.0 - t * 0.55) * 1.15
			mi.scale = Vector3.ONE * s
			mi.visible = true
		elif ctrl.fan_running:
			# Cyan inward negative-pressure suction streamlines converging into carbon plenum
			mi.material_override = _mat_capture
			var r: float = (1.0 - t) * 0.34
			mi.position = _origin + Vector3(
				0.26 * (1.0 - t) + cos(a) * r * 0.5,
				0.22 * (1.0 - t) * (0.4 + 0.6 * sin(a)),
				sin(a) * r
			)
			var s2: float = 0.55 + (1.0 - t) * 0.65
			mi.scale = Vector3.ONE * s2
			mi.visible = true
		else:
			mi.visible = false
