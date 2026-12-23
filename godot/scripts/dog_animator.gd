class_name DogAnimator
extends Node3D
## Procedural 4-leg articulated canine proxy scaled directly to dog_envelopes.json.
## Faces +X (walking direction), seats paws at local Y = 0 on top of the deck,
## executes diagonal walk/trot gait on WALK, rear-squat posture on POTTY_PAUSE,
## smooth exit when unoccupied, and immediate planted stance on FAULT_STOP.

const CycleControllerScript := preload("res://scripts/cycle_controller.gd")

var gait_phase: float = 0.0
var squat_amount: float = 0.0
var step_off_amount: float = 0.0
var is_highlighted: bool = false

var _body_pivot: Node3D
var _neck_pivot: Node3D
var _tail_pivot: Node3D
var _legs: Dictionary = {}  # key -> {"hip": Node3D, "knee": Node3D, "paw": Node3D, "paw_half_h": float, "phase_off": float, "is_rear": bool}

var _body_l: float = 0.66
var _sh_h: float = 0.52
var _hip_w: float = 0.26
var _tail_l: float = 0.32
var _leg_h: float = 0.32
var _curr_x: float = 0.08
var _idle_t: float = 0.0

var _mat_coat: StandardMaterial3D
var _mat_accent: StandardMaterial3D
var _mat_collar: StandardMaterial3D
var _mat_dark: StandardMaterial3D


func _init() -> void:
	_mat_coat = StandardMaterial3D.new()
	_mat_coat.albedo_color = Color(0.78, 0.57, 0.34, 1.0)
	_mat_coat.roughness = 0.78

	_mat_accent = StandardMaterial3D.new()
	_mat_accent.albedo_color = Color(0.56, 0.37, 0.20, 1.0)
	_mat_accent.roughness = 0.80

	_mat_collar = StandardMaterial3D.new()
	_mat_collar.albedo_color = Color(0.14, 0.66, 0.78, 1.0)
	_mat_collar.roughness = 0.45

	_mat_dark = StandardMaterial3D.new()
	_mat_dark.albedo_color = Color(0.10, 0.09, 0.09, 1.0)
	_mat_dark.roughness = 0.35

	_build_rig()


func set_highlighted(enabled: bool) -> void:
	is_highlighted = enabled
	for mat in [_mat_coat, _mat_accent, _mat_collar]:
		if mat == null:
			continue
		mat.emission_enabled = enabled
		if enabled:
			mat.emission = Color(0.16, 0.88, 1.0)
			mat.emission_energy_multiplier = 0.68


func get_min_paw_local_y() -> float:
	if _legs.is_empty() or _body_pivot == null:
		return 0.0
	var min_y: float = INF
	var xf_body := _body_pivot.transform
	for linfo in _legs.values():
		var hip: Node3D = linfo["hip"]
		var knee: Node3D = linfo["knee"]
		var paw: Node3D = linfo["paw"]
		var half_h: float = float(linfo["paw_half_h"])
		var xf_paw: Transform3D = xf_body * hip.transform * knee.transform * paw.transform
		var paw_bottom_y: float = xf_paw.origin.y - half_h
		if paw_bottom_y < min_y:
			min_y = paw_bottom_y
	return 0.0 if min_y == INF else min_y


func configure_envelope(env: Dictionary) -> void:
	_body_l = float(env.get("body_length_mm", 660.0)) * 0.001
	_sh_h = float(env.get("shoulder_height_mm", 520.0)) * 0.001
	_hip_w = float(env.get("hip_width_mm", 260.0)) * 0.001
	_tail_l = float(env.get("tail_length_mm", 320.0)) * 0.001
	_leg_h = _sh_h * 0.60
	_build_rig()


func _build_rig() -> void:
	for child in get_children():
		remove_child(child)
		child.queue_free()
	_legs.clear()

	_body_pivot = Node3D.new()
	_body_pivot.name = "BodyPivot"
	_body_pivot.position = Vector3(0.0, _leg_h, 0.0)
	add_child(_body_pivot)

	var torso_r: float = _hip_w * 0.44
	var torso_len: float = _body_l * 0.74

	# Main barrel torso aligned along X axis
	var torso := _make_capsule(torso_r, torso_len, _mat_coat)
	torso.rotation = Vector3(0.0, 0.0, PI * 0.5)
	torso.position = Vector3(0.0, torso_r * 0.45, 0.0)
	_body_pivot.add_child(torso)

	# Deeper chest sphere at +X
	var chest := _make_sphere(torso_r * 1.08, _mat_coat)
	chest.position = Vector3(torso_len * 0.34, torso_r * 0.42, 0.0)
	_body_pivot.add_child(chest)

	# Teal collar ring at base of neck
	var collar := _make_cylinder(torso_r * 0.62, torso_r * 0.24, _mat_collar)
	collar.position = Vector3(torso_len * 0.44, torso_r * 0.92, 0.0)
	collar.rotation = Vector3(0.0, 0.0, -0.55)
	_body_pivot.add_child(collar)

	# Articulated Neck + Head + Snout + Ears + Eyes + Nose
	_neck_pivot = Node3D.new()
	_neck_pivot.name = "NeckPivot"
	_neck_pivot.position = Vector3(torso_len * 0.44, torso_r * 0.96, 0.0)
	_body_pivot.add_child(_neck_pivot)

	var neck_h: float = _sh_h * 0.24
	var neck := _make_capsule(torso_r * 0.48, neck_h, _mat_coat)
	neck.position = Vector3(neck_h * 0.25, neck_h * 0.42, 0.0)
	neck.rotation = Vector3(0.0, 0.0, -0.42)
	_neck_pivot.add_child(neck)

	var head_r: float = _sh_h * 0.165
	var head_pos := Vector3(neck_h * 0.58, neck_h * 0.88, 0.0)
	var head := _make_sphere(head_r, _mat_coat)
	head.position = head_pos
	head.scale = Vector3(1.18, 0.96, 0.92)
	_neck_pivot.add_child(head)

	var snout := _make_capsule(head_r * 0.46, head_r * 1.15, _mat_accent)
	snout.rotation = Vector3(0.0, 0.0, PI * 0.5)
	snout.position = head_pos + Vector3(head_r * 1.05, -head_r * 0.18, 0.0)
	_neck_pivot.add_child(snout)

	var nose := _make_sphere(head_r * 0.22, _mat_dark)
	nose.position = head_pos + Vector3(head_r * 1.56, -head_r * 0.10, 0.0)
	_neck_pivot.add_child(nose)

	for sz in [-1.0, 1.0]:
		var eye := _make_sphere(head_r * 0.14, _mat_dark)
		eye.position = head_pos + Vector3(head_r * 0.82, head_r * 0.20, sz * head_r * 0.48)
		_neck_pivot.add_child(eye)

		var ear := _make_capsule(head_r * 0.22, head_r * 0.92, _mat_accent)
		ear.position = head_pos + Vector3(-head_r * 0.15, head_r * 0.25, sz * head_r * 0.82)
		ear.rotation = Vector3(sz * 0.28, 0.0, 0.16)
		_neck_pivot.add_child(ear)

	# Articulated Tail at -X rear
	_tail_pivot = Node3D.new()
	_tail_pivot.name = "TailPivot"
	_tail_pivot.position = Vector3(-torso_len * 0.48, torso_r * 0.72, 0.0)
	_body_pivot.add_child(_tail_pivot)

	var tail := _make_capsule(torso_r * 0.18, maxf(_tail_l * 0.78, 0.10), _mat_accent)
	tail.position = Vector3(-_tail_l * 0.34, _tail_l * 0.24, 0.0)
	tail.rotation = Vector3(0.0, 0.0, 0.85)
	_tail_pivot.add_child(tail)

	# 4 Articulated Legs (diagonal gait pairs: FL+RR = 0.0, FR+RL = PI)
	var leg_defs := [
		["FL",  torso_len * 0.34,  _hip_w * 0.36, 0.0, false],
		["FR",  torso_len * 0.34, -_hip_w * 0.36, PI,  false],
		["RL", -torso_len * 0.36,  _hip_w * 0.36, PI,  true],
		["RR", -torso_len * 0.36, -_hip_w * 0.36, 0.0, true],
	]
	var upper_len: float = _leg_h * 0.54
	var lower_len: float = _leg_h * 0.46
	var leg_r: float = maxf(_hip_w * 0.145, 0.018)

	for ld in leg_defs:
		var lname: String = ld[0]
		var lx: float = ld[1]
		var lz: float = ld[2]
		var ph: float = ld[3]
		var is_rear: bool = ld[4]

		var hip := Node3D.new()
		hip.name = "Leg_" + lname
		hip.position = Vector3(lx, torso_r * 0.12, lz)
		_body_pivot.add_child(hip)

		var upper := _make_capsule(leg_r, upper_len, _mat_coat)
		upper.position = Vector3(0.0, -upper_len * 0.5, 0.0)
		hip.add_child(upper)

		var knee := Node3D.new()
		knee.name = "Knee_" + lname
		knee.position = Vector3(0.0, -upper_len, 0.0)
		hip.add_child(knee)

		var lower := _make_capsule(leg_r * 0.84, lower_len, _mat_accent)
		lower.position = Vector3(0.0, -lower_len * 0.5, 0.0)
		knee.add_child(lower)

		var paw := _make_sphere(leg_r * 1.05, _mat_accent)
		paw.scale = Vector3(1.35, 0.65, 1.0)
		paw.position = Vector3(leg_r * 0.28, -lower_len + leg_r * 0.52, 0.0)
		knee.add_child(paw)

		_legs[lname] = {
			"hip": hip,
			"knee": knee,
			"paw": paw,
			"paw_half_h": leg_r * 1.05 * 0.65,
			"phase_off": ph,
			"is_rear": is_rear,
		}


func apply_state(
	ctrl: CycleControllerScript,
	dt: float,
	walk_x_m: float,
	potty_x_m: float,
	deck_y_m: float,
) -> void:
	_idle_t += dt
	var walking: bool = (ctrl.phase == "WALK" and ctrl.belt_speed_mps > 0.05 and not ctrl.interlock_blocked)
	var potty: bool = (ctrl.phase == "POTTY_PAUSE" and not ctrl.interlock_blocked)
	var absent: bool = (not ctrl.dog_present)

	if walking:
		gait_phase += dt * (4.2 + ctrl.belt_speed_mps * 4.8)

	var target_squat: float = 1.0 if potty else 0.0
	squat_amount = lerpf(squat_amount, target_squat, clampf(dt * 4.5, 0.0, 1.0))

	var target_off: float = 1.0 if absent else 0.0
	step_off_amount = lerpf(step_off_amount, target_off, clampf(dt * 4.2, 0.0, 1.0))

	var target_x: float = walk_x_m
	if potty:
		target_x = lerpf(walk_x_m, potty_x_m, 0.58)
	elif absent:
		target_x = walk_x_m + 0.58
	_curr_x = lerpf(_curr_x, target_x, clampf(dt * 4.0, 0.0, 1.0))

	position = Vector3(_curr_x, deck_y_m, 0.0)
	visible = step_off_amount < 0.88

	# Body pivot bob & rear squat pitch
	var walk_bob: float = absf(sin(gait_phase)) * 0.022 if walking else sin(_idle_t * 2.2) * 0.004
	var squat_drop: float = squat_amount * (_leg_h * 0.16)
	_body_pivot.position = Vector3(0.0, _leg_h + walk_bob - squat_drop, 0.0)
	var walk_pitch: float = sin(gait_phase * 0.5) * 0.03 if walking else 0.0
	# Positive Z rotation pitches -X rear downward and +X chest slightly up for clear potty squat
	_body_pivot.rotation = Vector3(0.0, 0.0, walk_pitch + squat_amount * 0.22)

	# Head & tail expression
	var head_nod: float = sin(gait_phase) * 0.05 if walking else sin(_idle_t * 1.4) * 0.04
	var head_yaw: float = sin(_idle_t * 0.85) * 0.14 if ctrl.phase == "IDLE" else 0.0
	_neck_pivot.rotation = Vector3(0.0, head_yaw, head_nod - squat_amount * 0.16)

	var wag_speed: float = 8.5 if walking else (2.4 if ctrl.phase == "IDLE" else 1.0)
	var wag_amp: float = 0.42 if walking else (0.18 if ctrl.phase == "IDLE" else 0.04)
	if ctrl.phase == "FAULT_STOP":
		wag_amp = 0.0
	_tail_pivot.rotation = Vector3(
		0.0,
		sin(_idle_t * wag_speed) * wag_amp,
		-squat_amount * 0.55  # lift tail cleanly up/away during potty posture
	)

	# 4-leg articulation
	for linfo in _legs.values():
		var hip: Node3D = linfo["hip"]
		var knee: Node3D = linfo["knee"]
		var ph: float = float(linfo["phase_off"])
		var is_rear: bool = bool(linfo["is_rear"])

		if walking:
			var s: float = sin(gait_phase + ph)
			var swing_amp: float = clampf(0.24 + ctrl.belt_speed_mps * 0.22, 0.24, 0.56)
			hip.rotation = Vector3(0.0, 0.0, s * swing_amp)
			var lift: float = maxf(0.0, cos(gait_phase + ph))
			knee.rotation = Vector3(0.0, 0.0, -lift * 0.52 if not is_rear else lift * 0.45)
		elif squat_amount > 0.02:
			if is_rear:
				hip.rotation = Vector3(0.0, 0.0, -0.76 * squat_amount)
				knee.rotation = Vector3(0.0, 0.0, 1.18 * squat_amount)
			else:
				hip.rotation = Vector3(0.0, 0.0, 0.12 * squat_amount)
				knee.rotation = Vector3(0.0, 0.0, -0.14 * squat_amount)
		else:
			hip.rotation = hip.rotation.lerp(Vector3.ZERO, clampf(dt * 8.0, 0.0, 1.0))
			knee.rotation = knee.rotation.lerp(Vector3.ZERO, clampf(dt * 8.0, 0.0, 1.0))

	# Dynamic deck-contact grounding: lowest paw bottom never clips below deck Y = 0
	var min_paw_y: float = get_min_paw_local_y()
	if walking:
		if min_paw_y < 0.0:
			_body_pivot.position.y -= min_paw_y
	else:
		_body_pivot.position.y -= min_paw_y


func _make_capsule(radius: float, height: float, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var m := CapsuleMesh.new()
	m.radius = radius
	m.height = maxf(height, radius * 2.02)
	m.radial_segments = 10
	m.rings = 4
	mi.mesh = m
	mi.material_override = mat
	return mi


func _make_sphere(radius: float, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var m := SphereMesh.new()
	m.radius = radius
	m.height = radius * 2.0
	m.radial_segments = 10
	m.rings = 6
	mi.mesh = m
	mi.material_override = mat
	return mi


func _make_cylinder(radius: float, height: float, mat: Material) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	var m := CylinderMesh.new()
	m.top_radius = radius
	m.bottom_radius = radius
	m.height = height
	m.radial_segments = 12
	mi.mesh = m
	mi.material_override = mat
	return mi
