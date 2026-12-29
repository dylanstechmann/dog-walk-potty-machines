class_name MachineRig
extends Node3D
## Manages one OpenSCAD-built .glb machine assembly in Godot:
## - Binds all 8 named articulated subassemblies + articulated procedural DogAnimator
## - Drives exploded-view offsets, X-ray cutaway frame, and dog-size clearance wireframe
## - Animates walking, potty posture, rotary gate/scraper, waste drawer, wash bar, and carbon fan
## - Supports clickable 3D subassembly AABB ray-picking and non-destructive cyan selection highlight

const CatalogLoaderScript := preload("res://scripts/catalog_loader.gd")
const CycleControllerScript := preload("res://scripts/cycle_controller.gd")
const DogAnimatorScript := preload("res://scripts/dog_animator.gd")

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

# Inner/moving subassemblies checked before outer structural frame during single-machine ray-pick
const PICK_PRIORITY_ORDER := [
	"wash_bar",
	"potty_gate",
	"waste_drawer",
	"odor_fan",
	"belt",
	"safety_guard",
	"dog_proxy",
	"frame",
]

# D03's splash wings turn about these pins (metres, +/-Z). The +Y wing of the drawing goes in first and ends up behind the other.
const D03_WING_PIN := Vector3(-0.135, 0.0, 0.2795)
const D03_WING_IN_DEG := [102.0, 90.0]

var machine_data: Dictionary = {}
var dog_envelopes: Dictionary = {}
var current_dog_size_id: String = "medium_22kg"
var selected_part_name: String = ""

var _model_root: Node3D = null
var _dog_anim: DogAnimatorScript = null
var _parts: Dictionary = {}
var belt_isolated := false
var _section_materials: Dictionary = {}
var guard_visible := false
var _base_pos: Dictionary = {}
var _base_rot: Dictionary = {}
var _base_scale: Dictionary = {}
var _orig_part_mats: Dictionary = {}  # part_name -> Dictionary(MeshInstance3D -> Material)

var _envelope_box: MeshInstance3D = null
var _tier_plaque: Label3D = null
var _d03_struts: Array[MeshInstance3D] = []
var _d03_wings: Array[Node3D] = []
var _d06_shutter: Node3D = null
var _d06_leaves: Array[MeshInstance3D] = []
var _d06_supply_indicator: StandardMaterial3D = null
var _d04_louver_root: Node3D = null
var _d04_louver_blades: Array[Node3D] = []

var _exploded_amount: float = 0.0
var _cutaway_enabled: bool = false
var _envelope_visible: bool = true
var _hide_dog_for_test_rig: bool = false
var _deck_folded_target: bool = false
var _fold_amount: float = 0.0
var _wing_amount: float = 0.0  # 0 = splash wings out, 1 = both swung in behind the deck
var _build_guide_active: bool = false
var _bg_active_parts: Array[String] = []
var _bg_completed_parts: Array[String] = []
var _hil_active: bool = false
var _hil_highlight_parts: Array[String] = []
var _hil_gate_deg: float = -1.0
var _hil_louver_deg: float = -1.0
var _louver_angle_deg: float = 10.0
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

	_dog_anim = DogAnimatorScript.new()
	_dog_anim.name = "ArticulatedDog"
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	_dog_anim.position = Vector3(
		float(sim_t.get("walk_zone_x_mm", 180.0)) * 0.001,
		float(sim_t.get("deck_surface_height_mm", 220.0)) * 0.001,
		0.0
	)
	add_child(_dog_anim)

	_split_d03_wings()
	_cache_part_materials()
	_build_d03_struts()
	_build_d04_louver()
	_build_d06_shutter()
	_build_envelope_wireframe()
	_build_tier_plaque()
	set_dog_size(current_dog_size_id)
	_apply_part_transforms()
	return true


func _clear_existing() -> void:
	if _model_root != null:
		_model_root.queue_free()
		_model_root = null
	if _dog_anim != null:
		_dog_anim.queue_free()
		_dog_anim = null
	if _envelope_box != null:
		_envelope_box.queue_free()
		_envelope_box = null
	if _tier_plaque != null:
		_tier_plaque.queue_free()
		_tier_plaque = null
	for st in _d03_struts:
		if is_instance_valid(st):
			st.queue_free()
	_d03_struts.clear()
	_d03_wings.clear()  # freed with the GLB subtree
	if _d04_louver_root != null:
		_d04_louver_root.queue_free()
		_d04_louver_root = null
	_d04_louver_blades.clear()
	# UV_SH is freed with its parent in the GLB subtree.
	_d06_shutter = null
	_d06_leaves.clear()
	_d06_supply_indicator = null
	_louver_angle_deg = 10.0
	_hil_louver_deg = -1.0
	_parts.clear()
	_base_pos.clear()
	_base_rot.clear()
	_base_scale.clear()
	_orig_part_mats.clear()
	selected_part_name = ""


func has_part(part_name: String) -> bool:
	return _parts.has(part_name)


func is_animated_dog_active() -> bool:
	return (
		(not _hide_dog_for_test_rig)
		and (not _build_guide_active)
		and (not _hil_active)
		and (not _deck_folded_target)
		and (_fold_amount < 0.05)
		and (_wing_amount < 0.05)
		and (_exploded_amount < 0.20)
		and (_dog_anim != null)
	)


func set_hil_highlight_parts(enabled: bool, parts: Array) -> void:
	_hil_active = enabled
	_hil_highlight_parts.clear()
	if enabled:
		for p in parts:
			_hil_highlight_parts.append(str(p))
		if _dog_anim != null:
			_dog_anim.visible = false
		if _parts.has("dog_proxy"):
			(_parts["dog_proxy"] as Node3D).visible = false
	else:
		set_hil_shutter(0.0, false)
		_hil_gate_deg = -1.0
		_gate_angle = 0.0
		_hil_louver_deg = -1.0
		_louver_angle_deg = 10.0
	_refresh_part_materials()
	_apply_part_transforms()


func set_louver_angle_direct(angle_deg: float) -> void:
	if str(machine_data.get("machine_id", "")) != "d04":
		return
	var clamped: float = clampf(angle_deg, 0.0, 90.0)
	_hil_louver_deg = clamped if _hil_active else -1.0
	_louver_angle_deg = clamped
	_update_d04_louver()


func get_louver_angle_deg() -> float:
	return _louver_angle_deg


func set_fold_angle_direct(frac: float, wings_in: bool = false) -> void:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var can_fold: bool = bool(sim_t.get("foldable_deck", false))
	_fold_amount = clampf(frac, 0.0, 1.0) if can_fold else 0.0
	_wing_amount = 1.0 if can_fold and (wings_in or _fold_amount > 0.0) else 0.0
	_deck_folded_target = (_fold_amount > 0.05)
	if _envelope_box != null:
		_envelope_box.visible = _envelope_visible and (not _deck_folded_target) and (not _hil_active)
	_apply_part_transforms()


func set_gate_angle_direct(angle_deg: float) -> void:
	_hil_gate_deg = angle_deg
	_gate_angle = deg_to_rad(angle_deg)
	_apply_part_transforms()


func set_deck_folded(folded: bool, snap: bool = false) -> void:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var can_fold: bool = bool(sim_t.get("foldable_deck", false))
	_deck_folded_target = folded and can_fold
	if snap:
		_fold_amount = 1.0 if _deck_folded_target else 0.0
		_wing_amount = _fold_amount
	if _envelope_box != null:
		_envelope_box.visible = _envelope_visible and (not _deck_folded_target)
	_apply_part_transforms()


func slot_section_active() -> bool:
	return _section_materials.has("belt")


func _section_material(part: String, shader: Shader) -> ShaderMaterial:
	if not _section_materials.has(part):
		var paint := ShaderMaterial.new()
		paint.shader = shader
		paint.set_shader_parameter("is_frame", part == "frame")
		_section_materials[part] = paint
		for mesh in _orig_part_mats[part]:
			mesh.material_override = paint
	return _section_materials[part]


func _show_slot_section(opening: Dictionary) -> void:
	var top: float = opening["height"]
	var thickness: float = opening["depth_data"]["slat_thickness_mm"]
	for part in ["belt", "frame"]:
		var material := _section_material(part, preload("res://scripts/slot_section.gdshader"))
		material.set_shader_parameter("cut_x", (opening["approach"]["back"] + 0.1) * 0.001)
		material.set_shader_parameter("top", top * 0.001)
		material.set_shader_parameter("bottom", (top - thickness) * 0.001)


func _show_guard_band(opening: Dictionary) -> void:
	var band: Array = opening["guard_data"]["height_band_mm"]
	for part in ["safety_guard", "frame"]:
		var material := _section_material(part, preload("res://scripts/guard_band.gdshader"))
		material.set_shader_parameter("height_band", Vector2(band[0], band[1]) * 0.001)
		material.set_shader_parameter("center_x", opening["rect"].get_center().x * 0.001)
		# Exclude end posts beyond the X range covered by the section data.
		var post: Rect2 = opening["approach"]["guard"]["walls"]["frame"]
		material.set_shader_parameter("post_x", Vector2(post.position.x, post.end.x) * 0.001)


func isolate_belt(enabled: bool, opening: Dictionary = {}) -> void:
	var state: Dictionary = opening.get("approach", {})
	var section := enabled and state.has("depth_case")
	var guard := enabled and state.has("guard")
	var changed := section != slot_section_active() or guard != guard_visible
	if changed:
		for part in _section_materials:
			for mesh in _orig_part_mats[part]:
				mesh.material_override = null
		_section_materials.clear()
	if section:
		_show_slot_section(opening)
	elif guard:
		_show_guard_band(opening)
	if enabled == belt_isolated and not changed:
		return
	guard_visible = guard
	belt_isolated = enabled
	for part in _parts:
		if part != "belt" and part != "dog_proxy":
			_parts[part].visible = not enabled or _section_materials.has(part)
	_update_d03_struts()
	_update_d04_louver()


func set_dog_hidden_for_test_rig(hidden: bool) -> void:
	if _hide_dog_for_test_rig != hidden:
		_hide_dog_for_test_rig = hidden
		if machine_data.get("machine_id") == "d04":
			_refresh_part_materials()
	if _dog_anim != null and hidden:
		_dog_anim.visible = false
	if _parts.has("dog_proxy") and hidden:
		(_parts["dog_proxy"] as Node3D).visible = false


func set_build_guide_stage(enabled: bool, active_parts: Array, completed_parts: Array) -> void:
	_build_guide_active = enabled
	_bg_active_parts.clear()
	_bg_completed_parts.clear()
	if enabled:
		for p in active_parts:
			_bg_active_parts.append(str(p))
		for p in completed_parts:
			_bg_completed_parts.append(str(p))
		if _dog_anim != null:
			_dog_anim.visible = false
		if _parts.has("dog_proxy"):
			(_parts["dog_proxy"] as Node3D).visible = false
	_refresh_part_materials()
	_apply_part_transforms()


func _cache_part_materials() -> void:
	_orig_part_mats.clear()
	for part_name in _parts.keys():
		var node: Node3D = _parts[part_name]
		var map: Dictionary = {}
		for mi in _collect_mesh_instances(node):
			var mat := mi.get_active_material(0)
			if mat != null:
				map[mi] = mat.duplicate()
		_orig_part_mats[part_name] = map


func _collect_mesh_instances(node: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if node is MeshInstance3D:
		out.append(node as MeshInstance3D)
	for child in node.get_children():
		out.append_array(_collect_mesh_instances(child))
	return out


func _split_d03_wings() -> void:
	## The model holds the fixed panes and the wings in one mesh. Give each wing its own node that turns about its hinge pin.
	if str(machine_data.get("machine_id", "")) != "d03" or not _parts.has("safety_guard"):
		return
	var guard: Node3D = _parts["safety_guard"]
	var whole := _collect_mesh_instances(guard)[0]
	var material := whole.get_active_material(0)
	var source := SurfaceTool.new()
	source.create_from(whole.mesh, 0)
	source.deindex()
	var arrays := source.commit_to_arrays()
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var pins: Array[Vector3] = []
	var pieces: Array[SurfaceTool] = []
	for i in range(3):  # the drawing's +Y wing (-Z here), its -Y wing, then the panes
		pins.append(D03_WING_PIN * Vector3(1.0, 1.0, [-1.0, 1.0, 0.0][i]) - guard.position * Vector3(1.0, 0.0, 1.0) if i < 2 else Vector3.ZERO)
		var piece := SurfaceTool.new()
		piece.begin(Mesh.PRIMITIVE_TRIANGLES)
		pieces.append(piece)
	for t in range(0, points.size(), 3):
		# A wing is everything ahead of its pin, except the hinge's 7 mm knuckle.
		var i := 0 if points[t].z < 0.0 else 1
		var ahead := true
		var reach := 0.0
		for v in range(t, t + 3):
			var off := points[v] - pins[i]
			ahead = ahead and off.x > 0.001
			reach = maxf(reach, Vector2(off.x, off.z).length())
		if not ahead or reach < 0.0036:
			i = 2
		for v in range(t, t + 3):
			pieces[i].set_normal(normals[v])
			pieces[i].add_vertex(points[v] - pins[i])
	whole.mesh = pieces[2].commit()
	whole.mesh.surface_set_material(0, material)
	for i in range(2):
		var wing := MeshInstance3D.new()
		wing.name = "D03SplashWing_%d" % i
		wing.mesh = pieces[i].commit()
		wing.mesh.surface_set_material(0, material)
		wing.position = pins[i]
		guard.add_child(wing)
		_d03_wings.append(wing)


func _turn_d03_wings() -> void:
	# One after the other, so they never cross. Coming out they go in reverse order.
	for i in range(_d03_wings.size()):
		var turn := clampf(_wing_amount * 2.0 - i, 0.0, 1.0)
		_d03_wings[i].rotation.y = deg_to_rad(D03_WING_IN_DEG[i] * turn) * (-1.0 if i == 0 else 1.0)


func _build_d03_struts() -> void:
	if str(machine_data.get("machine_id", "")) != "d03":
		return
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.20, 0.24, 0.30, 1.0)
	mat.metallic = 0.65
	mat.roughness = 0.32
	for i in range(2):
		var mi := MeshInstance3D.new()
		mi.name = "D03GasStrut_%d" % i
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.0065
		cyl.bottom_radius = 0.0065
		cyl.height = 1.0
		cyl.radial_segments = 14
		mi.mesh = cyl
		mi.material_override = mat
		add_child(mi)
		_d03_struts.append(mi)


func _update_d03_struts() -> void:
	if _d03_struts.size() != 2 or not _parts.has("belt"):
		return
	var show_struts: bool = _exploded_amount < 0.15
	if _build_guide_active:
		show_struts = ("belt" in _bg_active_parts) or ("belt" in _bg_completed_parts)
	var belt_node: Node3D = _parts["belt"]
	var sides := [-0.320, 0.320]
	for i in range(2):
		var strut: MeshInstance3D = _d03_struts[i]
		strut.visible = show_struts and not belt_isolated
		if not show_struts:
			continue
		var sz: float = sides[i]
		# Pins of the pull-type lift springs, as in src/dog_machines/fold_deck.py (the deck's own origin is its hinge)
		var p_cab := Vector3(-0.280, 0.550, sz)
		var p_deck: Vector3 = belt_node.transform * Vector3(0.136, 0.022, sz)
		var diff := p_deck - p_cab
		var dist := diff.length()
		if dist > 0.01:
			var up_axis := diff / dist
			var side_x := up_axis.cross(Vector3(0.0, 0.0, 1.0)).normalized()
			var side_z := side_x.cross(up_axis).normalized()
			strut.transform = Transform3D(Basis(side_x, up_axis, side_z), (p_cab + p_deck) * 0.5)
			strut.scale = Vector3(1.0, dist, 1.0)


func _build_d06_shutter() -> void:
	if machine_data.get("machine_id") != "d06" or not _parts.has("wash_bar"):
		return
	# The 96 x 680 mm hood underside is at CAD Z=1028 mm. Its parent wash_bar
	# pivots at Z=232 mm. Keep the illustrative overlay local to this part.
	_d06_shutter = Node3D.new()
	_d06_shutter.name = "UV_SH"
	_d06_shutter.position = Vector3(0.0, 0.796, 0.0)
	_parts["wash_bar"].add_child(_d06_shutter)
	_d06_shutter.visible = false

	var steel := StandardMaterial3D.new()
	steel.albedo_color = Color(0.17, 0.24, 0.31)
	steel.metallic = 0.5
	steel.emission_enabled = true
	steel.emission = Color(0.12, 0.17, 0.22)
	var blade := StandardMaterial3D.new()
	blade.albedo_color = Color(0.09, 0.64, 0.57)
	blade.metallic = 0.25
	blade.emission_enabled = true
	blade.emission = Color(0.05, 0.68, 0.55)
	blade.emission_energy_multiplier = 0.65
	var edge := StandardMaterial3D.new()
	edge.albedo_color = Color(0.68, 0.92, 0.84)
	edge.emission_enabled = true
	edge.emission = Color(0.32, 0.87, 0.77)

	# The central strip indicates electrical state only. There is no light source.
	_d06_supply_indicator = StandardMaterial3D.new()
	_d06_supply_indicator.albedo_color = Color(0.20, 0.27, 0.36)
	_d06_supply_indicator.emission = Color(0.12, 0.62, 1.0)
	_shutter_box(_d06_shutter, Vector3(0.094, 0.004, 0.660), Vector3(0, -0.002, 0), steel)
	_shutter_box(_d06_shutter, Vector3(0.025, 0.004, 0.630), Vector3(0, -0.006, 0), _d06_supply_indicator)
	for side in [-1.0, 1.0]:
		# Transverse guides support the two translating leaves at both ends.
		var guide := _shutter_box(_d06_shutter, Vector3(0.204, 0.028, 0.018), Vector3(0, -0.014, side * 0.339), steel)
		_shutter_box(guide, Vector3(0.178, 0.002, 0.004), Vector3(0, -0.015, 0), edge)
		_shutter_box(_d06_shutter, Vector3(0.008, 0.018, 0.660), Vector3(side * 0.100, -0.009, 0), steel)
		var leaf := _shutter_box(_d06_shutter, Vector3(0.048, 0.008, 0.660), Vector3(0, -0.015, 0), blade)
		_shutter_box(leaf, Vector3(0.004, 0.002, 0.656), Vector3(-side * 0.020, -0.005, 0), edge)
		for end_sign in [-1.0, 1.0]:
			var runner := _shutter_box(leaf, Vector3(0.022, 0.012, 0.030), Vector3(0, -0.010, end_sign * 0.313), steel)
			_shutter_box(runner, Vector3(0.010, 0.002, 0.014), Vector3(0, -0.007, 0), edge)
		_d06_leaves.append(leaf)


func _shutter_box(parent: Node3D, dimensions: Vector3, at: Vector3, mat: Material) -> MeshInstance3D:
	var piece := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = dimensions
	piece.mesh = box
	piece.position = at
	piece.material_override = mat
	parent.add_child(piece)
	return piece


func hil_shutter_visible() -> bool:
	return _d06_shutter != null and _d06_shutter.visible


func set_hil_shutter(open_pct: float, powered: bool) -> void:
	if _d06_shutter == null:
		return
	_d06_shutter.visible = _hil_active
	if _d06_supply_indicator.emission_enabled != powered:
		_d06_supply_indicator.emission_enabled = powered
	var offset := 0.024 + 0.048 * clampf(open_pct * 0.01, 0.0, 1.0)
	_d06_leaves[0].position.x = -offset
	_d06_leaves[1].position.x = offset


func _build_d04_louver() -> void:
	if str(machine_data.get("machine_id", "")) != "d04":
		return
	_d04_louver_root = Node3D.new()
	_d04_louver_root.name = "D04FailOpenLouver"
	# Sits atop rooftop HEPA+carbon turret at X=-410, Z=1282 mm -> Godot (-0.41, 1.282, 0.0)
	_d04_louver_root.position = Vector3(-0.41, 1.282, 0.0)
	add_child(_d04_louver_root)

	var frame_mat := StandardMaterial3D.new()
	frame_mat.albedo_color = Color(0.24, 0.28, 0.34, 1.0)
	frame_mat.metallic = 0.60
	frame_mat.roughness = 0.36

	# Twin side hinge cheeks along Z = +/-0.132 m supporting opposing butterfly spring hinges
	for sz in [-0.132, 0.132]:
		var cheek := MeshInstance3D.new()
		var cb := BoxMesh.new()
		cb.size = Vector3(0.260, 0.022, 0.014)
		cheek.mesh = cb
		cheek.material_override = frame_mat
		cheek.position = Vector3(0.0, 0.011, sz)
		_d04_louver_root.add_child(cheek)

	var blade_mat := StandardMaterial3D.new()
	blade_mat.albedo_color = Color(0.88, 0.56, 0.18, 1.0)
	blade_mat.metallic = 0.25
	blade_mat.roughness = 0.42
	blade_mat.emission_enabled = true
	blade_mat.emission = Color(0.82, 0.48, 0.12)
	blade_mat.emission_energy_multiplier = 0.22

	var pin_mat := StandardMaterial3D.new()
	pin_mat.albedo_color = Color(0.76, 0.80, 0.85, 1.0)
	pin_mat.metallic = 0.82
	pin_mat.roughness = 0.24

	# Opposing twin butterfly blades hinged at local X = -0.122 (rear, swings +Z) & +0.122 (front, swings -Z)
	for side_sign in [-1.0, 1.0]:
		var pivot := Node3D.new()
		pivot.name = "LOUV1_BladePivot_%s" % ("Rear" if side_sign < 0.0 else "Front")
		pivot.position = Vector3(side_sign * 0.122, 0.018, 0.0)
		_d04_louver_root.add_child(pivot)

		var pin := MeshInstance3D.new()
		var cyl := CylinderMesh.new()
		cyl.top_radius = 0.006
		cyl.bottom_radius = 0.006
		cyl.height = 0.278
		cyl.radial_segments = 12
		pin.mesh = cyl
		pin.rotation.x = PI * 0.5
		pin.material_override = pin_mat
		pivot.add_child(pin)

		var leaf := MeshInstance3D.new()
		var lb := BoxMesh.new()
		lb.size = Vector3(0.118, 0.008, 0.248)
		leaf.mesh = lb
		leaf.material_override = blade_mat
		# Extend inward toward X=0 from each outer hinge pin so opening lifts both blades cleanly up like wings
		leaf.position = Vector3(-side_sign * 0.059, 0.004, 0.0)
		pivot.add_child(leaf)

		_d04_louver_blades.append(pivot)

	_update_d04_louver()


func _update_d04_louver() -> void:
	if _d04_louver_root == null or _d04_louver_blades.size() != 2:
		return
	var show_louver: bool = true
	if _build_guide_active:
		show_louver = ("odor_fan" in _bg_active_parts) or ("odor_fan" in _bg_completed_parts)
	_d04_louver_root.visible = show_louver and not belt_isolated
	var fan_eo: Vector3 = _get_explode_offset_m("odor_fan") * _exploded_amount
	var bg_lift: float = 0.045 if (_build_guide_active and ("odor_fan" in _bg_active_parts) and _bg_active_parts.size() < 6) else 0.0
	_d04_louver_root.position = Vector3(-0.41, 1.282 + bg_lift, 0.0) + fan_eo
	var ang_deg: float = _hil_louver_deg if (_hil_active and _hil_louver_deg >= 0.0) else _louver_angle_deg
	var rad: float = deg_to_rad(clampf(ang_deg, 0.0, 90.0))
	# Rear blade (extends +X): +rot.z lifts +X tip upward; Front blade (extends -X): -rot.z lifts -X tip upward
	_d04_louver_blades[0].rotation = Vector3(0.0, 0.0, rad)
	_d04_louver_blades[1].rotation = Vector3(0.0, 0.0, -rad)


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
	var env: Dictionary = dog_envelopes[size_id]
	if _dog_anim != null:
		_dog_anim.configure_envelope(env)
		var sim_t: Dictionary = machine_data.get("sim_tuning", {})
		var walk_x: float = float(sim_t.get("walk_zone_x_mm", 120.0)) * 0.001
		var deck_y: float = float(sim_t.get("deck_surface_height_mm", 220.0)) * 0.001
		_dog_anim.position = Vector3(walk_x, deck_y, 0.0)
	if _parts.has("dog_proxy"):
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
	_refresh_part_materials()


func set_selected_part(part_name: String) -> void:
	selected_part_name = part_name if _parts.has(part_name) else ""
	_refresh_part_materials()


func _refresh_part_materials() -> void:
	if _dog_anim != null:
		_dog_anim.set_highlighted((not _build_guide_active) and selected_part_name == "dog_proxy")
	for pname in _orig_part_mats.keys():
		var mats: Dictionary = _orig_part_mats[pname]
		var is_sel: bool = (pname == selected_part_name)
		var is_xray: bool = pname == "frame" and (
			_cutaway_enabled or (_hide_dog_for_test_rig and machine_data.get("machine_id") == "d04")
		)
		var is_bg_active: bool = _build_guide_active and (pname in _bg_active_parts)
		var is_bg_done: bool = _build_guide_active and (pname in _bg_completed_parts)
		var is_bg_future: bool = _build_guide_active and (pname != "dog_proxy") and (not is_bg_active) and (not is_bg_done)
		var is_hil_hl: bool = _hil_active and (pname in _hil_highlight_parts)
		var auto_bg_xray: bool = (
			(_build_guide_active and pname == "frame" and (not is_bg_active)
				and (("wash_bar" in _bg_active_parts) or ("potty_gate" in _bg_active_parts) or ("waste_drawer" in _bg_active_parts)))
			or (_hil_active and pname == "frame" and (not is_hil_hl)
				and (("wash_bar" in _hil_highlight_parts) or ("potty_gate" in _hil_highlight_parts) or ("waste_drawer" in _hil_highlight_parts)))
		)
		for mi in mats.keys():
			if not is_instance_valid(mi):
				continue
			var orig: Material = mats[mi]
			if not (orig is StandardMaterial3D):
				mi.set_surface_override_material(0, orig)
				continue
			if is_bg_future:
				var ghost := (orig as StandardMaterial3D).duplicate() as StandardMaterial3D
				ghost.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				ghost.albedo_color = Color(0.32, 0.68, 0.96, 0.16)
				ghost.emission_enabled = true
				ghost.emission = Color(0.18, 0.50, 0.84)
				ghost.emission_energy_multiplier = 0.20
				ghost.cull_mode = BaseMaterial3D.CULL_DISABLED
				ghost.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				mi.set_surface_override_material(0, ghost)
				continue
			if not is_sel and not is_xray and not is_bg_active and not is_hil_hl and not auto_bg_xray:
				mi.set_surface_override_material(0, orig)
				continue
			var mat := (orig as StandardMaterial3D).duplicate() as StandardMaterial3D
			if is_xray or auto_bg_xray:
				mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				mat.albedo_color.a = 0.22 if is_xray else 0.30
				mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			if is_hil_hl:
				mat.emission_enabled = true
				mat.emission = Color(0.98, 0.52, 0.16)
				mat.emission_energy_multiplier = 0.78
			elif is_bg_active:
				mat.emission_enabled = true
				mat.emission = Color(1.0, 0.78, 0.22) if is_sel else Color(0.14, 0.88, 1.0)
				mat.emission_energy_multiplier = 0.82 if is_sel else 0.68
			elif is_sel:
				mat.emission_enabled = true
				mat.emission = Color(0.16, 0.88, 1.0)
				mat.emission_energy_multiplier = 0.78
			mi.set_surface_override_material(0, mat)


func set_envelope_visible(enabled: bool) -> void:
	_envelope_visible = enabled
	if _envelope_box != null:
		_envelope_box.visible = enabled and (not _deck_folded_target)


func get_odor_origin_local() -> Vector3:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var arr: Array = sim_t.get("odor_plume_origin_mm", [-420.0, 0.0, 260.0])
	return Vector3(float(arr[0]) * 0.001, float(arr[2]) * 0.001, -float(arr[1]) * 0.001)


func _world_transform(node: Node3D) -> Transform3D:
	if node.is_inside_tree():
		return node.global_transform
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur is Node3D:
		xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func get_wash_bar_world_pos() -> Vector3:
	if _parts.has("wash_bar"):
		var box := get_part_aabb_world("wash_bar")
		if box.size.length_squared() > 1e-6:
			return box.get_center()
		return _world_transform(_parts["wash_bar"] as Node3D).origin
	return _world_transform(self).origin + Vector3(0.0, 0.16, 0.0)


func get_potty_zone_world_pos() -> Vector3:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var px: float = float(sim_t.get("potty_zone_x_mm", -300.0)) * 0.001
	var py: float = float(sim_t.get("deck_surface_height_mm", 220.0)) * 0.001
	return _world_transform(self).origin + Vector3(px, py, 0.0)


func get_showroom_aabb_world() -> AABB:
	var fp: Array = machine_data.get("deployed_footprint_mm", [1500.0, 720.0, 1000.0])
	var sx: float = float(fp[0]) * 0.001
	var sy: float = float(fp[2]) * 0.001
	var sz: float = float(fp[1]) * 0.001
	return AABB(
		_world_transform(self).origin + Vector3(-sx * 0.5, 0.0, -sz * 0.5),
		Vector3(sx, sy, sz)
	)


func get_part_aabb_world(part_name: String) -> AABB:
	var target_node: Node3D = null
	if part_name == "dog_proxy" and is_animated_dog_active():
		target_node = _dog_anim
	elif _parts.has(part_name):
		target_node = _parts[part_name]
	if target_node == null or not target_node.visible:
		return AABB()
	var combined := AABB()
	var has_any := false
	for mi in _collect_mesh_instances(target_node):
		if mi.mesh == null or not mi.visible:
			continue
		var box_w := _transform_aabb(mi.mesh.get_aabb(), _world_transform(mi))
		if not has_any:
			combined = box_w
			has_any = true
		else:
			combined = combined.merge(box_w)
	return combined


func _transform_aabb(box: AABB, xf: Transform3D) -> AABB:
	var p := box.position
	var s := box.size
	var corners: Array[Vector3] = [
		Vector3(p.x, p.y, p.z),
		Vector3(p.x + s.x, p.y, p.z),
		Vector3(p.x, p.y + s.y, p.z),
		Vector3(p.x, p.y, p.z + s.z),
		Vector3(p.x + s.x, p.y + s.y, p.z),
		Vector3(p.x + s.x, p.y, p.z + s.z),
		Vector3(p.x, p.y + s.y, p.z + s.z),
		Vector3(p.x + s.x, p.y + s.y, p.z + s.z),
	]
	var first: Vector3 = xf * corners[0]
	var out := AABB(first, Vector3.ZERO)
	for i in range(1, corners.size()):
		out = out.expand(xf * corners[i])
	return out


func pick_part_by_ray(ray_origin: Vector3, ray_dir: Vector3) -> String:
	var seg_end := ray_origin + ray_dir.normalized() * 40.0
	var best_inner := ""
	var best_inner_dist := INF
	var guard_hit := false
	var frame_hit := false

	for pname in PICK_PRIORITY_ORDER:
		var box := get_part_aabb_world(pname)
		if box.size.length_squared() < 1e-6:
			continue
		var hit = box.intersects_segment(ray_origin, seg_end)
		if hit != null:
			if pname == "frame":
				frame_hit = true
			elif pname == "safety_guard":
				guard_hit = true
			else:
				var d: float = ray_origin.distance_to(hit as Vector3)
				if d < best_inner_dist:
					best_inner_dist = d
					best_inner = pname

	if not best_inner.is_empty():
		return best_inner
	if guard_hit:
		return "safety_guard"
	return "frame" if frame_hit else ""


func apply_cycle_state(ctrl: CycleControllerScript, dt: float) -> void:
	var sim_t: Dictionary = machine_data.get("sim_tuning", {})
	var walk_x: float = float(sim_t.get("walk_zone_x_mm", 180.0)) * 0.001
	var potty_x: float = float(sim_t.get("potty_zone_x_mm", -410.0)) * 0.001
	var deck_y: float = float(sim_t.get("deck_surface_height_mm", 220.0)) * 0.001
	var delta_potty_x: float = potty_x - walk_x

	if ctrl.belt_speed_mps > 0.01:
		_anim_phase += dt * (4.0 + ctrl.belt_speed_mps * 4.5)

	if ctrl.fan_running:
		_fan_angle += dt * 11.0

	# The deck can only fold once both splash wings are in, and they can only come out once it is down.
	var fold_step := maxf(dt, 0.0) * 1.4
	if _deck_folded_target and _wing_amount < 1.0:
		_wing_amount = move_toward(_wing_amount, 1.0, fold_step)
	elif _deck_folded_target or _fold_amount > 0.0:
		_fold_amount = move_toward(_fold_amount, 1.0 if _deck_folded_target else 0.0, fold_step)
	else:
		_wing_amount = move_toward(_wing_amount, 0.0, fold_step)

	if str(machine_data.get("machine_id", "")) == "d04" and not _hil_active:
		var louver_fail_open: bool = bool(ctrl.faults.get("power_loss", false)) or bool(ctrl.faults.get("odor_fan_off", false)) or (not ctrl.fan_running)
		var target_louver: float = 85.0 if louver_fail_open else 10.0
		_louver_angle_deg = move_toward(_louver_angle_deg, target_louver, maxf(dt, 0.0) * 260.0)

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

	if _dog_anim != null:
		if is_animated_dog_active():
			_dog_anim.apply_state(ctrl, dt, walk_x, potty_x, deck_y)
		else:
			_dog_anim.visible = false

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
	var use_anim_dog: bool = is_animated_dog_active()

	if _dog_anim != null:
		if not use_anim_dog:
			_dog_anim.visible = false
		elif ctrl == null:
			_dog_anim.visible = true

	for part_name in _parts.keys():
		var n3: Node3D = _parts[part_name]
		var bp: Vector3 = _base_pos[part_name]
		var br: Vector3 = _base_rot[part_name]
		var eo: Vector3 = _get_explode_offset_m(part_name) * exp_scale

		var dyn_pos := Vector3.ZERO
		var dyn_rot := Vector3.ZERO

		if part_name == "dog_proxy":
			if _hide_dog_for_test_rig or _build_guide_active or _hil_active or _deck_folded_target or _fold_amount > 0.05 or _wing_amount > 0.05 or use_anim_dog:
				n3.visible = false
			elif ctrl != null:
				n3.visible = ctrl.dog_present or exp_scale >= 0.20
			else:
				n3.visible = exp_scale >= 0.20

		if part_name != "dog_proxy":
			n3.scale = _base_scale[part_name]

		if _build_guide_active:
			if part_name in _bg_active_parts and part_name != "frame" and _bg_active_parts.size() < 6:
				dyn_pos.y += 0.045
				if part_name == "waste_drawer":
					dyn_pos.z += 0.30
				elif part_name == "wash_bar":
					dyn_pos.z -= 0.14
		else:
			if mid == "d03" and _fold_amount > 0.001 and part_name == "belt":
				# Hinge pivot at (-58, 0, 152) mm (28 mm from rear rail edge): +88 deg folds deck cleanly upright
				dyn_rot.z += deg_to_rad(88.0) * _fold_amount
			if _hil_active and _hil_gate_deg >= 0.0 and part_name == "potty_gate":
				dyn_rot.z = deg_to_rad(_hil_gate_deg)
			if ctrl != null:
				match part_name:
					"belt":
						if ctrl.belt_speed_mps > 0.01 and _fold_amount < 0.05:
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
						dyn_pos.x = _dog_x_offset
						if ctrl.phase == "WALK" and ctrl.belt_speed_mps > 0.05:
							dyn_pos.y = absf(sin(_anim_phase)) * 0.032
							dyn_rot.z = sin(_anim_phase * 0.5) * 0.05
						elif _dog_squat > 0.02:
							dyn_pos.y = -0.045 * _dog_squat
							dyn_rot.z = 0.14 * _dog_squat

		n3.position = bp + eo + dyn_pos
		n3.rotation = br + dyn_rot
	_turn_d03_wings()
	_update_d03_struts()
	_update_d04_louver()
