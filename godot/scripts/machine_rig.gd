class_name MachineRig
extends Node3D
## Manages one OpenSCAD-built .glb machine assembly in Godot:
## - Binds all 8 named articulated subassemblies
## - Drives exploded-view offsets, X-ray cutaway frame, and dog-size clearance wireframe
## - Animates walking, potty posture, rotary gate/scraper, waste drawer, wash bar, and carbon fan

const CatalogLoaderScript := preload("res://scripts/catalog_loader.gd")
const CycleControllerScript := preload("res://scripts/cycle_controller.gd")

const PART_EXPLODE_OFFSETS_M := {
	"frame": Vector3(0.0, 0.0, 0.0),
	"belt": Vector3(0.0, 0.17, 0.0),
	"potty_gate": Vector3(-0.16, 0.09, 0.0),
	"waste_drawer": Vector3(0.0, -0.06, 0.34),
	"wash_bar": Vector3(0.0, -0.09, -0.26),
	"odor_fan": Vector3(-0.22, 0.22, 0.0),
	"safety_guard": Vector3(0.0, 0.32, 0.0),
	"dog_proxy": Vector3(0.0, 0.42, 0.0),
}

var machine_data: Dictionary = {}
var dog_envelopes: Dictionary = {}
var current_dog_size_id: String = "medium_22kg"

var _model_root: Node3D = null
var _parts: Dictionary = {}
var _base_pos: Dictionary = {}
var _base_rot: Dictionary = {}
var _base_scale: Dictionary = {}
var _orig_frame_mats: Dictionary = {}

var _envelope_box: MeshInstance3D = null
var _tier_plaque: Label3D = null

var _exploded_amount: float = 0.0
var _cutaway_enabled: bool = false
var _envelope_visible: bool = true
var _anim_phase: float = 0.0
var _fan_angle: float = 0.0
var _gate_angle: float = 0.0
var _drawer_slide: float = 0.0
var _wash_x: float = 0.0
var _wash_phase: float = 0.0
var _dog_x_offset: float = 0.0
var _dog_squat: float = 0.0


func load_machine(data: Dictionary, envelopes: Dictionary) -> bool:
	machine_data = data
	dog_envelopes = envelopes
	_clear_existing()

	var model_path: String = str(data.get("model_res_path", ""))
	_model_root = CatalogLoaderScript.load_glb_scene(model_path)
	if _model_root == null:
		return false
	add_child(_model_root)

	for part_name in PART_EXPLODE_OFFSETS_M.keys():
		var node := _model_root.find_child(part_name, true, false)
		if node != null and node is Node3D:
			var n3 := node as Node3D
			_parts[part_name] = n3
			_base_pos[part_name] = n3.position
			_base_rot[part_name] = n3.rotation
			_base_scale[part_name] = n3.scale

	_cache_frame_materials()
	_build_envelope_wireframe()
	_build_tier_plaque()
	set_dog_size(current_dog_size_id)
	return true


func _clear_existing() -> void:
	if _model_root != null:
		_model_root.queue_free()
		_model_root = null
	if _envelope_box != null:
		_envelope_box.queue_free()
		_envelope_box = null
	if _tier_plaque != null:
		_tier_plaque.queue_free()
		_tier_plaque = null
	_parts.clear()
	_base_pos.clear()
	_base_rot.clear()
	_base_scale.clear()
	_orig_frame_mats.clear()


func has_part(part_name: String) -> bool:
	return _parts.has(part_name)


func _cache_frame_materials() -> void:
	if not _parts.has("frame"):
		return
	var frame_node: Node3D = _parts["frame"]
	for mi in _collect_mesh_instances(frame_node):
		var mat := mi.get_active_material(0)
		if mat != null:
			_orig_frame_mats[mi] = mat.duplicate()


func _collect_mesh_instances(node: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if node is MeshInstance3D:
		out.append(node as MeshInstance3D)
	for child in node.get_children():
		out.append_array(_collect_mesh_instances(child))
	return out


func _build_tier_plaque() -> void:
	var tier: String = str(machine_data.get("home_fit_tier", "Tier A"))
	var code: String = str(machine_data.get("code", "D00"))
	var short_name: String = str(machine_data.get("short_name", ""))
	var fp: Array = machine_data.get("deployed_footprint_mm", [1400.0, 700.0, 950.0])
	var top_y: float = float(fp[2]) * 0.001 + 0.40

	_tier_plaque = Label3D.new()
	_tier_plaque.text = "%s · %s\n%s" % [code, tier, short_name]
	_tier_plaque.font_size = 36
	_tier_plaque.pixel_size = 0.0026
	_tier_plaque.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_tier_plaque.outline_size = 8
	_tier_plaque.outline_modulate = Color(0.05, 0.07, 0.10, 0.95)
	if tier == "Tier A":
		_tier_plaque.modulate = Color(0.32, 0.92, 0.56, 1.0)
	elif tier == "Tier B":
		_tier_plaque.modulate = Color(0.98, 0.72, 0.24, 1.0)
	else:
		_tier_plaque.modulate = Color(0.96, 0.36, 0.36, 1.0)
	_tier_plaque.position = Vector3(0.0, top_y, 0.0)
	_tier_plaque.visible = false
	add_child(_tier_plaque)


func set_plaque_visible(show_plaque: bool) -> void:
	if _tier_plaque != null:
		_tier_plaque.visible = show_plaque


func _build_envelope_wireframe() -> void:
	_envelope_box = MeshInstance3D.new()
	_envelope_box.name = "DogClearanceEnvelope"
	add_child(_envelope_box)
	_refresh_envelope_wireframe()


func _refresh_envelope_wireframe() -> void:
	if _envelope_box == null or not dog_envelopes.has(current_dog_size_id):
		return
	var env: Dictionary = dog_envelopes[current_dog_size_id]
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var deck_y: float = float(sim_t.get("deck_surface_height_mm", 220.0)) * 0.001
	var req_l: float = float(env.get("required_deck_length_mm", 980.0)) * 0.001
	var req_w: float = float(env.get("required_deck_width_mm", 440.0)) * 0.001
	var req_h: float = float(env.get("required_headroom_mm", 680.0)) * 0.001

	var fits: bool = current_dog_fits()
	var col := Color(0.18, 0.92, 0.52, 0.92) if fits else Color(0.98, 0.24, 0.24, 0.98)

	var im := ImmediateMesh.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = col
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var hx := req_l * 0.5
	var hz := req_w * 0.5
	var y0 := deck_y + 0.006
	var y1 := deck_y + req_h
	var cx := float(sim_t.get("walk_zone_x_mm", 120.0)) * 0.001 - 0.12

	var corners := [
		Vector3(cx - hx, y0, -hz),
		Vector3(cx + hx, y0, -hz),
		Vector3(cx + hx, y0, hz),
		Vector3(cx - hx, y0, hz),
		Vector3(cx - hx, y1, -hz),
		Vector3(cx + hx, y1, -hz),
		Vector3(cx + hx, y1, hz),
		Vector3(cx - hx, y1, hz),
	]
	var edges := [
		[0, 1], [1, 2], [2, 3], [3, 0],
		[4, 5], [5, 6], [6, 7], [7, 4],
		[0, 4], [1, 5], [2, 6], [3, 7],
	]
	im.surface_begin(Mesh.PRIMITIVE_LINES, mat)
	for e in edges:
		im.surface_add_vertex(corners[e[0]])
		im.surface_add_vertex(corners[e[1]])
	im.surface_end()
	_envelope_box.mesh = im
	_envelope_box.visible = _envelope_visible


func set_dog_size(size_id: String) -> void:
	if not dog_envelopes.has(size_id):
		return
	current_dog_size_id = size_id
	if _parts.has("dog_proxy"):
		var env: Dictionary = dog_envelopes[size_id]
		var med: Dictionary = dog_envelopes.get("medium_22kg", env)
		var sx: float = float(env["body_length_mm"]) / float(med["body_length_mm"])
		var sy: float = float(env["shoulder_height_mm"]) / float(med["shoulder_height_mm"])
		var sz: float = float(env["hip_width_mm"]) / float(med["hip_width_mm"])
		var base_s: Vector3 = _base_scale["dog_proxy"]
		(_parts["dog_proxy"] as Node3D).scale = Vector3(base_s.x * sx, base_s.y * sy, base_s.z * sz)
	_refresh_envelope_wireframe()


func current_dog_fit_info() -> Dictionary:
	var fit_map: Dictionary = machine_data.get("dog_fit", {})
	return fit_map.get(current_dog_size_id, {"fits": true, "reasons": []})


func current_dog_fits() -> bool:
	return bool(current_dog_fit_info().get("fits", true))


func set_exploded(amount: float) -> void:
	_exploded_amount = clampf(amount, 0.0, 1.0)
	_apply_part_transforms()


func set_cutaway(enabled: bool) -> void:
	_cutaway_enabled = enabled
	if not _parts.has("frame"):
		return
	for mi in _orig_frame_mats.keys():
		if not is_instance_valid(mi):
			continue
		var orig: Material = _orig_frame_mats[mi]
		if enabled and orig is StandardMaterial3D:
			var xray := (orig as StandardMaterial3D).duplicate() as StandardMaterial3D
			xray.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			xray.albedo_color.a = 0.22
			xray.cull_mode = BaseMaterial3D.CULL_DISABLED
			mi.set_surface_override_material(0, xray)
		else:
			mi.set_surface_override_material(0, orig)


func set_envelope_visible(enabled: bool) -> void:
	_envelope_visible = enabled
	if _envelope_box != null:
		_envelope_box.visible = enabled


func get_odor_origin_local() -> Vector3:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var arr: Array = sim_t.get("odor_plume_origin_mm", [-420.0, 0.0, 260.0])
	return Vector3(float(arr[0]) * 0.001, float(arr[2]) * 0.001, -float(arr[1]) * 0.001)


func get_showroom_aabb_world() -> AABB:
	var fp: Array = machine_data.get("deployed_footprint_mm", [1500.0, 720.0, 1000.0])
	var sx: float = float(fp[0]) * 0.001
	var sy: float = float(fp[2]) * 0.001
	var sz: float = float(fp[1]) * 0.001
	return AABB(
		global_position + Vector3(-sx * 0.5, 0.0, -sz * 0.5),
		Vector3(sx, sy, sz)
	)


func apply_cycle_state(ctrl: CycleControllerScript, dt: float) -> void:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var walk_x: float = float(sim_t.get("walk_zone_x_mm", 180.0)) * 0.001
	var potty_x: float = float(sim_t.get("potty_zone_x_mm", -410.0)) * 0.001
	var delta_potty_x: float = potty_x - walk_x

	if ctrl.belt_speed_mps > 0.01:
		_anim_phase += dt * (4.0 + ctrl.belt_speed_mps * 4.5)

	if ctrl.fan_running:
		_fan_angle += dt * 11.0

	# Strictly freeze waste gate, drawer, and wash bar whenever safety interlock is active
	if not ctrl.interlock_blocked:
		var target_gate: float = 1.25 if ctrl.gate_open else 0.0
		_gate_angle = lerpf(_gate_angle, target_gate, clampf(dt * 5.0, 0.0, 1.0))

		var target_drawer: float = 0.14 if ctrl.phase == "WASTE_CAPTURE" else 0.0
		_drawer_slide = lerpf(_drawer_slide, target_drawer, clampf(dt * 4.0, 0.0, 1.0))

		if ctrl.wash_active:
			_wash_phase += dt * 3.8
			_wash_x = sin(_wash_phase) * 0.10
		else:
			_wash_x = lerpf(_wash_x, 0.0, clampf(dt * 4.0, 0.0, 1.0))

	var target_dog_x: float = 0.0
	var target_squat: float = 0.0
	if ctrl.phase == "POTTY_PAUSE":
		target_dog_x = clampf(delta_potty_x * 0.55, -0.32, 0.0)
		target_squat = 1.0
	elif not ctrl.dog_present:
		target_dog_x = 0.55
		target_squat = 0.0
	_dog_x_offset = lerpf(_dog_x_offset, target_dog_x, clampf(dt * 3.5, 0.0, 1.0))
	_dog_squat = lerpf(_dog_squat, target_squat, clampf(dt * 4.0, 0.0, 1.0))

	_apply_part_transforms(ctrl)


func _get_explode_offset_m(part_name: String) -> Vector3:
	var per_machine: Dictionary = machine_data.get("explode_offsets_m", {})
	if per_machine.has(part_name):
		var arr: Array = per_machine[part_name]
		if arr.size() == 3:
			return Vector3(float(arr[0]), float(arr[1]), float(arr[2]))
	return PART_EXPLODE_OFFSETS_M.get(part_name, Vector3.ZERO)


func _apply_part_transforms(ctrl: CycleControllerScript = null) -> void:
	var mid: String = str(machine_data.get("machine_id", "d01"))
	var exp_scale: float = _exploded_amount

	for part_name in _parts.keys():
		var n3: Node3D = _parts[part_name]
		var bp: Vector3 = _base_pos[part_name]
		var br: Vector3 = _base_rot[part_name]
		var eo: Vector3 = _get_explode_offset_m(part_name) * exp_scale

		var dyn_pos := Vector3.ZERO
		var dyn_rot := Vector3.ZERO

		if ctrl != null:
			match part_name:
				"belt":
					if ctrl.belt_speed_mps > 0.01:
						dyn_pos.x = sin(_anim_phase * 2.0) * 0.012
				"potty_gate":
					dyn_rot.z = _gate_angle
				"waste_drawer":
					dyn_pos.z = _drawer_slide
				"wash_bar":
					dyn_pos.x = _wash_x
				"odor_fan":
					if mid in ["d04", "d06"]:
						dyn_rot.y = _fan_angle
					elif mid != "d05":
						dyn_rot.x = _fan_angle
				"dog_proxy":
					n3.visible = ctrl.dog_present or exp_scale > 0.15
					dyn_pos.x = _dog_x_offset
					if ctrl.phase == "WALK" and ctrl.belt_speed_mps > 0.05:
						dyn_pos.y = absf(sin(_anim_phase)) * 0.032
						dyn_rot.z = sin(_anim_phase * 0.5) * 0.05
					elif _dog_squat > 0.02:
						dyn_pos.y = -0.045 * _dog_squat
						dyn_rot.z = 0.14 * _dog_squat

		n3.position = bp + eo + dyn_pos
		n3.rotation = br + dyn_rot
