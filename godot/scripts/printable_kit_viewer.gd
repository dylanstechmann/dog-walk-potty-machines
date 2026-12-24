class_name PrintableKitViewer
extends Node3D
## Loads and displays the OpenSCAD-compiled 20-part desktop-FDM printable prototype kit
## (res://assets/models/printable_stls_kit.glb) on a 4x5 studio workshop platter (Y = 0),
## surrounded by a crisp 250 x 210 x 210 mm desktop-FDM build-volume wireframe envelope.
## Supports ray-pick selection and non-destructive cyan highlight for the HUD Inspector.

const CatalogLoaderScript := preload("res://scripts/catalog_loader.gd")

const PART_ORDER := [
	"d01_45cfm_radial_impeller_168mm",
	"d01_tether_breakaway_clip_15n",
	"d01_slat_end_shroud_clip",
	"d01_twist_bagger_funnel_collar",
	"d02_radial_impeller_176mm",
	"d02_underbelt_glide_rail_clip",
	"d02_wash_nozzle_manifold_block",
	"d02_load_cell_isolation_mount",
	"d03_40cfm_radial_impeller_190mm",
	"d03_stow_interlock_cam_bracket",
	"d03_compact_mist_nozzle_block",
	"d03_fold_latch_detent_housing",
	"d04_80cfm_turret_impeller_204mm",
	"d04_louver_fail_open_hinge_bracket",
	"d04_hepa_carbon_filter_latch",
	"d04_open_portal_breakbeam_hood",
	"d05_weight_interlock_latch_14mm",
	"d05_curved_glide_rail_segment",
	"d05_eddy_caliper_magnet_carrier",
	"d05_charcoal_chimney_cartridge",
]

const SHORT_LABELS := {
	"d01_45cfm_radial_impeller_168mm": "D01 45CFM Rotor",
	"d01_tether_breakaway_clip_15n": "D01 15N Clip",
	"d01_slat_end_shroud_clip": "D01 Slat Shroud",
	"d01_twist_bagger_funnel_collar": "D01 Funnel",
	"d02_radial_impeller_176mm": "D02 Impeller",
	"d02_underbelt_glide_rail_clip": "D02 Rail Clip",
	"d02_wash_nozzle_manifold_block": "D02 Wash Block",
	"d02_load_cell_isolation_mount": "D02 Load Mount",
	"d03_40cfm_radial_impeller_190mm": "D03 40CFM Rotor",
	"d03_stow_interlock_cam_bracket": "D03 STOW1 Cam",
	"d03_compact_mist_nozzle_block": "D03 Mist Block",
	"d03_fold_latch_detent_housing": "D03 Fold Latch",
	"d04_80cfm_turret_impeller_204mm": "D04 80CFM Rotor",
	"d04_louver_fail_open_hinge_bracket": "D04 LOUV1 Hinge",
	"d04_hepa_carbon_filter_latch": "D04 Filter Latch",
	"d04_open_portal_breakbeam_hood": "D04 Portal Hood",
	"d05_weight_interlock_latch_14mm": "D05 14mm Latch",
	"d05_curved_glide_rail_segment": "D05 Curved Rail",
	"d05_eddy_caliper_magnet_carrier": "D05 Eddy Caliper",
	"d05_charcoal_chimney_cartridge": "D05 Charcoal",
}

var kit_data: Dictionary = {}
var selected_part_name: String = ""

var _model_root: Node3D = null
var _platter_mat: MeshInstance3D = null
var _build_volume_cage: MeshInstance3D = null
var _cage_label: Label3D = null
var _parts: Dictionary = {}        # part_name -> Node3D
var _parts_meta: Dictionary = {}   # part_name -> Dictionary from catalog.json
var _base_pos: Dictionary = {}     # part_name -> Vector3
var _orig_mats: Dictionary = {}    # part_name -> Dictionary(MeshInstance3D -> Material)
var _labels: Dictionary = {}       # part_name -> Label3D
var _exploded_amount: float = 0.0
var _fdm_vol_m: Vector3 = Vector3(0.250, 0.210, 0.210)


func load_kit(data: Dictionary) -> bool:
	kit_data = data
	_clear_existing()

	var vol_mm: Array = data.get("fdm_build_volume_mm", [250.0, 210.0, 210.0])
	if vol_mm.size() == 3:
		_fdm_vol_m = Vector3(
			float(vol_mm[0]) * 0.001,
			float(vol_mm[2]) * 0.001,
			float(vol_mm[1]) * 0.001
		)

	var model_path: String = str(data.get("model_res_path", "res://assets/models/printable_stls_kit.glb"))
	_model_root = CatalogLoaderScript.load_glb_scene(model_path)
	if _model_root == null:
		return false
	add_child(_model_root)

	for item in data.get("parts", []):
		var pname: String = str(item.get("part_name", ""))
		if not pname.is_empty():
			_parts_meta[pname] = item

	for pname in PART_ORDER:
		var node := _model_root.find_child(pname, true, false)
		if node != null and node is Node3D:
			var n3 := node as Node3D
			_parts[pname] = n3
			_base_pos[pname] = n3.position
			var mats: Dictionary = {}
			for mi in _collect_mesh_instances(n3):
				var m := mi.get_active_material(0)
				if m != null:
					mats[mi] = m.duplicate()
			_orig_mats[pname] = mats
			_attach_part_label(pname, n3)

	_build_workshop_platter()
	_build_fdm_volume_cage()
	_update_cage_position()
	_apply_layout()
	return _parts.size() == PART_ORDER.size()


func _clear_existing() -> void:
	if _model_root != null:
		_model_root.queue_free()
		_model_root = null
	if _platter_mat != null:
		_platter_mat.queue_free()
		_platter_mat = null
	if _build_volume_cage != null:
		_build_volume_cage.queue_free()
		_build_volume_cage = null
	_cage_label = null
	_parts.clear()
	_parts_meta.clear()
	_base_pos.clear()
	_orig_mats.clear()
	_labels.clear()
	selected_part_name = ""


func _collect_mesh_instances(node: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if node is MeshInstance3D:
		out.append(node as MeshInstance3D)
	for child in node.get_children():
		out.append_array(_collect_mesh_instances(child))
	return out


func _machine_label_color(mid: String) -> Color:
	if mid == "d01":
		return Color(0.76, 0.64, 1.0, 1.0)
	if mid == "d04":
		return Color(0.98, 0.56, 0.82, 1.0)
	if mid == "d05":
		return Color(0.98, 0.76, 0.36, 1.0)
	if mid == "d03":
		return Color(0.34, 0.94, 0.66, 1.0)
	return Color(0.45, 0.90, 0.98, 1.0)


func _attach_part_label(pname: String, node: Node3D) -> void:
	var meta: Dictionary = _parts_meta.get(pname, {})
	var b: Dictionary = meta.get("bounds_mm", {})
	var h_m: float = float(b.get("size_z", 35.0)) * 0.001 + 0.052
	# Wave 9A Minor #9: lift labels cleanly above wide impellers, funnels, and charcoal chimney
	var extra_h: float = 0.012
	if pname in [
		"d01_45cfm_radial_impeller_168mm",
		"d01_twist_bagger_funnel_collar",
		"d02_radial_impeller_176mm",
		"d03_40cfm_radial_impeller_190mm",
		"d04_80cfm_turret_impeller_204mm",
		"d05_charcoal_chimney_cartridge",
	]:
		extra_h = 0.032
	elif pname in [
		"d01_tether_breakaway_clip_15n",
		"d02_underbelt_glide_rail_clip",
		"d03_stow_interlock_cam_bracket",
		"d04_louver_fail_open_hinge_bracket",
		"d05_curved_glide_rail_segment",
	]:
		extra_h = 0.030
	elif pname in [
		"d01_slat_end_shroud_clip",
		"d02_load_cell_isolation_mount",
		"d03_fold_latch_detent_housing",
		"d04_hepa_carbon_filter_latch",
		"d04_open_portal_breakbeam_hood",
	]:
		extra_h = 0.024

	var lbl := Label3D.new()
	lbl.text = str(SHORT_LABELS.get(pname, pname))
	lbl.font_size = 14
	lbl.pixel_size = 0.00115
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.outline_size = 5
	lbl.outline_modulate = Color(0.04, 0.06, 0.09, 0.95)
	lbl.modulate = _machine_label_color(str(meta.get("machine_id", "d02")))
	lbl.position = Vector3(0.0, h_m + extra_h, 0.0)
	node.add_child(lbl)
	_labels[pname] = lbl


func _build_workshop_platter() -> void:
	_platter_mat = MeshInstance3D.new()
	_platter_mat.name = "WorkshopPlatter"
	var box := BoxMesh.new()
	box.size = Vector3(0.94, 0.006, 1.18)
	_platter_mat.mesh = box
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.11, 0.14, 0.19, 1.0)
	mat.roughness = 0.88
	mat.metallic = 0.08
	_platter_mat.material_override = mat
	_platter_mat.position = Vector3(0.0, -0.003, 0.0)
	add_child(_platter_mat)


func _build_fdm_volume_cage() -> void:
	_build_volume_cage = MeshInstance3D.new()
	_build_volume_cage.name = "FDMBuildVolumeCage"
	var hx: float = _fdm_vol_m.x * 0.5
	var hy: float = _fdm_vol_m.y
	var hz: float = _fdm_vol_m.z * 0.5

	var im := ImmediateMesh.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(0.30, 0.92, 0.68, 0.92)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA

	var corners := [
		Vector3(-hx, 0.003, -hz),
		Vector3(hx, 0.003, -hz),
		Vector3(hx, 0.003, hz),
		Vector3(-hx, 0.003, hz),
		Vector3(-hx, hy, -hz),
		Vector3(hx, hy, -hz),
		Vector3(hx, hy, hz),
		Vector3(-hx, hy, hz),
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
	_build_volume_cage.mesh = im

	_cage_label = Label3D.new()
	_cage_label.text = "FDM 250×210×210 mm"
	_cage_label.font_size = 14
	_cage_label.pixel_size = 0.0012
	_cage_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_cage_label.outline_size = 5
	_cage_label.outline_modulate = Color(0.04, 0.06, 0.09, 0.95)
	_cage_label.modulate = Color(0.36, 0.96, 0.72, 1.0)
	_cage_label.position = Vector3(0.0, hy + 0.030, 0.0)
	_build_volume_cage.add_child(_cage_label)
	add_child(_build_volume_cage)


func _update_cage_position() -> void:
	if _build_volume_cage == null:
		return
	var focus_name: String = selected_part_name
	if focus_name.is_empty() or not _parts.has(focus_name):
		focus_name = "d05_weight_interlock_latch_14mm" if _parts.has("d05_weight_interlock_latch_14mm") else ""
	if not focus_name.is_empty() and _parts.has(focus_name):
		var p: Vector3 = (_parts[focus_name] as Node3D).position
		_build_volume_cage.position = Vector3(p.x, 0.0, p.z)
		if _cage_label != null:
			if p.z > 0.18:
				_cage_label.position = Vector3(0.0, 0.014, _fdm_vol_m.z * 0.5 + 0.042)
			else:
				_cage_label.position = Vector3(0.0, _fdm_vol_m.y + 0.092, 0.0)
	else:
		_build_volume_cage.position = Vector3.ZERO
		if _cage_label != null:
			_cage_label.position = Vector3(0.0, _fdm_vol_m.y + 0.092, 0.0)


func has_build_volume_cage() -> bool:
	return _build_volume_cage != null and _build_volume_cage.mesh != null


func get_part_count() -> int:
	return _parts.size()


func get_part_info(pname: String) -> Dictionary:
	return _parts_meta.get(pname, {})


func set_exploded(amount: float) -> void:
	_exploded_amount = clampf(amount, 0.0, 1.0)
	_apply_layout()


func _apply_layout() -> void:
	if _parts.is_empty():
		return
	var exp_lift: float = _exploded_amount * 0.08
	for pname in PART_ORDER:
		if not _parts.has(pname):
			continue
		var n3: Node3D = _parts[pname]
		var bp: Vector3 = _base_pos[pname]
		var radial: Vector3 = Vector3(bp.x, 0.0, bp.z) * (_exploded_amount * 0.28)
		n3.position = bp + radial + Vector3(0.0, exp_lift, 0.0)
	_update_cage_position()


func _world_transform(node: Node3D) -> Transform3D:
	if node.is_inside_tree():
		return node.global_transform
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur is Node3D:
		xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func get_part_aabb_world(pname: String) -> AABB:
	if not _parts.has(pname):
		return AABB()
	var n3: Node3D = _parts[pname]
	var combined := AABB()
	var has_any := false
	for mi in _collect_mesh_instances(n3):
		if mi.mesh == null:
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
	var best_name := ""
	var best_dist := INF
	var seg_end := ray_origin + ray_dir.normalized() * 40.0
	for pname in PART_ORDER:
		if not _parts.has(pname):
			continue
		var box := get_part_aabb_world(pname)
		if box.size.length_squared() < 1e-6:
			continue
		var hit = box.intersects_segment(ray_origin, seg_end)
		if hit != null:
			var d: float = ray_origin.distance_to(hit as Vector3)
			if d < best_dist:
				best_dist = d
				best_name = pname
	return best_name


func set_selected_part(pname: String) -> void:
	selected_part_name = pname if _parts.has(pname) else ""
	for fname in _orig_mats.keys():
		var mats: Dictionary = _orig_mats[fname]
		var is_sel: bool = (fname == selected_part_name)
		for mi in mats.keys():
			if not is_instance_valid(mi):
				continue
			var orig: Material = mats[mi]
			if is_sel and orig is StandardMaterial3D:
				var hi := (orig as StandardMaterial3D).duplicate() as StandardMaterial3D
				hi.emission_enabled = true
				hi.emission = Color(0.18, 0.88, 1.0)
				hi.emission_energy_multiplier = 0.78
				mi.set_surface_override_material(0, hi)
			else:
				mi.set_surface_override_material(0, orig)
		if _labels.has(fname):
			var lbl: Label3D = _labels[fname]
			if is_sel:
				lbl.modulate = Color(1.0, 0.92, 0.30, 1.0)
			else:
				lbl.modulate = _machine_label_color(str(_parts_meta.get(fname, {}).get("machine_id", "d02")))
	_update_cage_position()
