class_name CameraRig
extends Node3D
## Damped orbital studio camera with mouse drag orbit/pan, zoom, click detection, and presets.

signal clicked_screen_pos(screen_pos: Vector2)

@export var yaw: float = 0.68
@export var pitch: float = 0.42
@export var distance: float = 2.65
@export var target: Vector3 = Vector3(0.0, 0.46, 0.0)

var _target_yaw: float = 0.68
var _target_pitch: float = 0.42
var _target_distance: float = 2.65
var _target_pos: Vector3 = Vector3(0.0, 0.46, 0.0)

var _shutter_view := false
var _gauge_view := false
var _orbiting: bool = false
var _panning: bool = false
var _press_pos: Vector2 = Vector2.ZERO
var _camera: Camera3D = null


func _ready() -> void:
	_camera = get_node_or_null("Camera3D") as Camera3D
	_apply_transform()


func focus_single(machine_height_m: float = 0.95, snap: bool = false) -> void:
	_gauge_view = false
	_shutter_view = false
	_target_pos = Vector3(0.0, machine_height_m * 0.46, 0.0)
	_target_yaw = 0.64
	_target_pitch = 0.36
	_target_distance = clampf(machine_height_m * 2.4 + 0.55, 2.35, 3.6)
	if snap:
		snap_to_target()


func focus_shutter(snap: bool = false) -> void:
	_gauge_view = false
	_shutter_view = true
	# View the D06 shutter from inside the tunnel, below the overhead hood.
	_target_pos = Vector3(-0.46, 1.01, 0.0)
	_target_yaw = 0.42
	_target_pitch = -0.72
	_target_distance = 1.04
	if snap:
		snap_to_target()


func focus_showroom(snap: bool = false) -> void:
	_gauge_view = false
	_shutter_view = false
	_target_pos = Vector3(0.0, 0.35, 0.05)
	_target_yaw = 0.88
	_target_pitch = 0.56
	_target_distance = 9.4
	if snap:
		snap_to_target()


func focus_gauge(point: Vector3, snap: bool = false, section: bool = false, guard: bool = false) -> void:
	_shutter_view = false
	_gauge_view = true
	_target_pos = point
	_target_yaw = 0.22 if section else 0.36
	_target_pitch = 0.125 if section else 0.42
	_target_distance = 0.46 if guard else 0.34
	if snap:
		snap_to_target()


func track_gauge(point: Vector3) -> void:
	# Keep the user's orbit and zoom when comparing neighboring openings.
	_target_pos = point


func _min_distance() -> float:
	if _gauge_view:
		return 0.2
	return 0.72 if _shutter_view else 1.1


func focus_test_rig(standalone: bool = true, snap: bool = false, tall_host: bool = false) -> void:
	_gauge_view = false
	_shutter_view = false
	if standalone:
		_target_pos = Vector3(0.02, 0.12, 0.02)
		_target_yaw = 0.72
		_target_pitch = 0.54
		_target_distance = 1.65
	else:
		_target_pos = Vector3(-0.04, 0.45 if tall_host else 0.36, 0.18)
		_target_yaw = 0.84
		_target_pitch = 0.44
		_target_distance = 3.04 if tall_host else 2.85
	if snap:
		snap_to_target()


func focus_build_guide(machine_height_m: float = 0.95, snap: bool = false) -> void:
	_gauge_view = false
	_shutter_view = false
	_target_pos = Vector3(0.0, machine_height_m * 0.42, 0.02)
	_target_yaw = 0.72
	_target_pitch = 0.34
	_target_distance = clampf(machine_height_m * 2.25 + 0.48, 2.25, 3.35)
	if snap:
		snap_to_target()


func focus_printable_kit(snap: bool = false) -> void:
	_gauge_view = false
	_shutter_view = false
	_target_pos = Vector3(0.0, 0.05, 0.0)
	_target_yaw = 1.26
	_target_pitch = 0.66
	_target_distance = 1.92
	if snap:
		snap_to_target()


func snap_to_target() -> void:
	yaw = _target_yaw
	pitch = _target_pitch
	distance = _target_distance
	target = _target_pos
	_apply_transform()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_orbiting = true
				_press_pos = mb.position
			else:
				if _orbiting and mb.position.distance_to(_press_pos) < 8.0:
					clicked_screen_pos.emit(mb.position)
				_orbiting = false
		elif mb.button_index == MOUSE_BUTTON_RIGHT or mb.button_index == MOUSE_BUTTON_MIDDLE:
			_panning = mb.pressed
		elif mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_target_distance = clampf(_target_distance * 0.90, _min_distance(), 14.0)
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_target_distance = clampf(_target_distance * 1.11, _min_distance(), 14.0)
	elif event is InputEventMouseMotion:
		var mm := event as InputEventMouseMotion
		if _orbiting:
			_target_yaw -= mm.relative.x * 0.0075
			_target_pitch = clampf(_target_pitch + mm.relative.y * 0.0065, -0.90 if _shutter_view else 0.06, 1.42)
		elif _panning and _camera != null:
			var right := _camera.global_transform.basis.x
			var up := _camera.global_transform.basis.y
			var pan_scale := _target_distance * 0.0014
			_target_pos -= right * (mm.relative.x * pan_scale)
			_target_pos += up * (mm.relative.y * pan_scale)


func _process(dt: float) -> void:
	var k := clampf(dt * 8.0, 0.0, 1.0)
	yaw = lerpf(yaw, _target_yaw, k)
	pitch = lerpf(pitch, _target_pitch, k)
	distance = lerpf(distance, _target_distance, k)
	target = target.lerp(_target_pos, k)
	_apply_transform()


func get_camera() -> Camera3D:
	return _camera


func _apply_transform() -> void:
	if _camera == null:
		return
	var offset := Vector3(
		cos(pitch) * cos(yaw) * distance,
		sin(pitch) * distance,
		cos(pitch) * sin(yaw) * distance
	)
	_camera.position = target + offset
	_camera.look_at(target, Vector3.UP)
