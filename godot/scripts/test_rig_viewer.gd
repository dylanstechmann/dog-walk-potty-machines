class_name TestRigViewer
extends Node3D
## Empty fixture kit and residential overlays. Cradle positions come from the belt mesh
## projection in the catalog. No ballast, contact mechanics or hardware readings are simulated.

const GaugeApproach := preload("res://scripts/gauge_approach.gd")
const GuardCheck := preload("res://scripts/guard_check.gd")
const GAUGE := "paw_pinch_go_nogo_gauge"
const OpeningMap := preload("res://scripts/opening_map.gd")
const PadCoverage := preload("res://scripts/pad_coverage.gd")
const ZoneFitDiagramScript := preload("res://scripts/zone_fit_diagram.gd")
const CatalogLoaderScript := preload("res://scripts/catalog_loader.gd")

const FIXTURE_ORDER := [
	"occupancy_dummy_ballast_cradle",
	"paw_pinch_go_nogo_gauge",
	"sto_drop_timer_mount",
	"pedal_abuse_load_adapter",
	"thermal_and_splash_probe_bracket",
	"smoke_tracer_plenum_shroud",
]

var rig_data: Dictionary = {}
var machines_by_id: Dictionary = {}
var layout_mode: String = "standalone"
var selected_fixture_name: String = ""
var pose: Dictionary = {}
var protocol_index := -1
var opening: Dictionary = {}
var zone_mode: String = ""
var _groups: Dictionary = {}
var _locator: MeshInstance3D
var _locator_label: Label3D
var _gauge_paint: ShaderMaterial
var _gauge_marks: Node3D

var _model_root: Node3D = null
var _fixtures: Dictionary = {}       # part_name -> Node3D
var _fixtures_meta: Dictionary = {}  # part_name -> Dictionary from catalog.json
var _base_pos: Dictionary = {}       # part_name -> Vector3
var _orig_mats: Dictionary = {}      # part_name -> Dictionary(MeshInstance3D -> Material)
var _labels: Dictionary = {}         # part_name -> Label3D
var _exploded_amount: float = 0.0


func load_rig(data: Dictionary, machines_map: Dictionary = {}) -> bool:
	rig_data = data
	machines_by_id = machines_map
	_clear_existing()

	var model_path: String = str(data.get("model_res_path", "res://assets/models/ctp_test_rig.glb"))
	_model_root = CatalogLoaderScript.load_glb_scene(model_path)
	if _model_root == null:
		return false
	add_child(_model_root)

	for item in data.get("fixtures", []):
		var pname: String = str(item.get("part_name", ""))
		if not pname.is_empty():
			_fixtures_meta[pname] = item

	for pname in FIXTURE_ORDER:
		var node := _model_root.find_child(pname, true, false)
		if node != null and node is Node3D:
			var n3 := node as Node3D
			_fixtures[pname] = n3
			_base_pos[pname] = n3.position
			var mats: Dictionary = {}
			for mi in _collect_mesh_instances(n3):
				var m := mi.get_active_material(0)
				if m != null:
					mats[mi] = m.duplicate()
			_orig_mats[pname] = mats
			_attach_protocol_label(pname, n3)

	if _fixtures.has(GAUGE):
		_build_gauge_marks()
	_locator = MeshInstance3D.new()
	_locator.mesh = BoxMesh.new()
	var marker_mat := StandardMaterial3D.new()
	marker_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	marker_mat.albedo_color = OpeningMap.GOLD
	marker_mat.no_depth_test = true
	# Keep the locator legible through the translucent booth and side panels.
	marker_mat.render_priority = 10
	_locator.material_override = marker_mat
	_locator.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_model_root.add_child(_locator)
	_locator_label = Label3D.new()
	_locator_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_locator_label.modulate = OpeningMap.GOLD
	_locator_label.no_depth_test = true
	_locator_label.outline_render_priority = 11
	_locator_label.render_priority = 12
	_locator_label.font_size = 22
	_locator_label.pixel_size = 0.00195
	_locator_label.outline_size = 8
	_locator_label.position.y = 0.095
	_locator.add_child(_locator_label)
	set_layout_mode(layout_mode)
	return _fixtures.size() == FIXTURE_ORDER.size()


func _clear_existing() -> void:
	if _model_root != null:
		_model_root.queue_free()
		_model_root = null
	_fixtures.clear()
	_fixtures_meta.clear()
	_base_pos.clear()
	_orig_mats.clear()
	_labels.clear()
	selected_fixture_name = ""


func _collect_mesh_instances(node: Node) -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	if node is MeshInstance3D:
		out.append(node as MeshInstance3D)
	for child in node.get_children():
		out.append_array(_collect_mesh_instances(child))
	return out


func _attach_protocol_label(pname: String, node: Node3D) -> void:
	var meta: Dictionary = _fixtures_meta.get(pname, {})
	var protos: Array = meta.get("protocols", [])
	var b: Dictionary = meta.get("bounds_mm", {})
	var h_m: float = float(b.get("size_z", 120.0)) * 0.001 + 0.085

	var lbl := Label3D.new()
	lbl.text = "/".join(protos) if not protos.is_empty() else pname
	lbl.font_size = 22
	lbl.pixel_size = 0.00195
	lbl.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	lbl.outline_size = 6
	lbl.outline_modulate = Color(0.04, 0.06, 0.09, 0.95)
	lbl.modulate = Color(0.45, 0.90, 0.98, 1.0)
	var extra_h: float = 0.0
	if pname == "sto_drop_timer_mount":
		extra_h = 0.145
	elif pname == "thermal_and_splash_probe_bracket":
		extra_h = 0.090
	elif pname == "smoke_tracer_plenum_shroud":
		extra_h = 0.065
	lbl.position = Vector3(0.0, h_m + extra_h, 0.0)
	node.add_child(lbl)
	_labels[pname] = lbl


func get_fixture_count() -> int:
	return _fixtures.size()


func get_fixture_info(pname: String) -> Dictionary:
	return _fixtures_meta.get(pname, {})


func set_exploded(amount: float) -> void:
	_exploded_amount = clampf(amount, 0.0, 1.0)
	_apply_layout()


func has_overlay(mid: String) -> bool:
	var fits: Dictionary = rig_data.get("deck_fit_verification", {})
	return fits.has(mid) and (machines_by_id.is_empty() or machines_by_id.has(mid))


func host_id() -> String:
	return layout_mode.trim_suffix("_overlay") if layout_mode != "standalone" else ""


func set_layout_mode(mode: String) -> void:
	var mid := mode.trim_suffix("_overlay")
	layout_mode = mode if mode.ends_with("_overlay") and has_overlay(mid) else "standalone"
	pose = {}
	zone_mode = ""
	_groups = {} if layout_mode == "standalone" else OpeningMap.openings(rig_data["deck_fit_verification"][mid])
	# Labels follow the same per-machine eligibility as the checklist and inspector.
	for part in _labels:
		var ids: Array[String] = []
		for row in rig_data["ctp_protocol_matrix"]:
			var assigned: Array = row["fixtures"] if layout_mode == "standalone" else row["by_machine"][mid]["rig_fixtures"]
			if part in assigned:
				ids.append(row["test_id"])
		var label: Label3D = _labels[part]
		label.text = "/".join(ids) if not ids.is_empty() else "Spare"
		if part == FIXTURE_ORDER[0]:
			label.position.y = 0.285 if mid == "d05" else 0.335
	set_selected_fixture("")
	if layout_mode == "standalone":
		_apply_layout()
	else:
		set_pose("center")


func set_pose(preset: String) -> void:
	if PadCoverage.PRESETS.has(preset):
		set_travel(PadCoverage.PRESETS[preset])


func set_travel(step: int) -> void:
	if layout_mode == "standalone" or not opening.is_empty():
		return
	var fit: Dictionary = rig_data["deck_fit_verification"][host_id()]
	var next_pose := PadCoverage.project(fit["preview"], clampi(step, 0, 100))
	if next_pose.is_empty():
		return
	pose = next_pose
	_apply_layout()


func _apply_layout() -> void:
	if _fixtures.is_empty():
		return
	if approaching():
		_place_gauge()
		return
	var exp_lift: float = _exploded_amount * 0.14
	if layout_mode == "standalone":
		for i in range(FIXTURE_ORDER.size()):
			var pname: String = FIXTURE_ORDER[i]
			if not _fixtures.has(pname):
				continue
			var n3: Node3D = _fixtures[pname]
			var bp: Vector3 = _base_pos[pname]
			var radial: Vector3 = Vector3(bp.x, 0.0, bp.z) * (_exploded_amount * 0.35)
			n3.position = bp + radial + Vector3(0.0, exp_lift, 0.0)
	else:
		var fit: Dictionary = rig_data["deck_fit_verification"][host_id()]
		if pose.is_empty():
			return
		var side_z: float = float(fit["usable_deck_width_mm"]) * 0.0005 + 0.38
		var cradle := _fixtures["occupancy_dummy_ballast_cradle"] as Node3D
		cradle.position = Vector3(float(pose["center_x_mm"]), float(pose["base_z_mm"]), 0.0) * 0.001
		# Arrange the other 5 bench fixtures cleanly on the inspection mat with non-overlapping badge lanes
		var side_positions := {
			"paw_pinch_go_nogo_gauge": Vector3(0.74, 0.0, side_z - 0.02),
			"sto_drop_timer_mount": Vector3(0.48, 0.0, side_z + 0.13),
			"pedal_abuse_load_adapter": Vector3(-0.06, 0.0, side_z - 0.02),
			"thermal_and_splash_probe_bracket": Vector3(-0.34, 0.0, side_z + 0.08),
			"smoke_tracer_plenum_shroud": Vector3(-0.88, 0.0, side_z + 0.02),
		}
		for pname in side_positions.keys():
			if _fixtures.has(pname):
				(_fixtures[pname] as Node3D).position = (side_positions[pname] as Vector3) + Vector3(0.0, exp_lift * 0.5, 0.0)


func _world_transform(node: Node3D) -> Transform3D:
	if node.is_inside_tree():
		return node.global_transform
	var xf := Transform3D.IDENTITY
	var cur: Node = node
	while cur != null and cur is Node3D:
		xf = (cur as Node3D).transform * xf
		cur = cur.get_parent()
	return xf


func get_fixture_world_y(pname: String) -> float:
	if not _fixtures.has(pname):
		return -1.0
	return _world_transform(_fixtures[pname] as Node3D).origin.y


func get_fixture_aabb_world(pname: String) -> AABB:
	if not _fixtures.has(pname):
		return AABB()
	var n3: Node3D = _fixtures[pname]
	var combined := AABB()
	var has_any := false
	for mi in _collect_mesh_instances(n3):
		if mi.mesh == null:
			continue
		var local_box := mi.mesh.get_aabb()
		var xf := _world_transform(mi)
		var box_w := _transform_aabb(local_box, xf)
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


func pick_fixture_by_ray(ray_origin: Vector3, ray_dir: Vector3) -> String:
	var best_name := ""
	var best_dist := INF
	var seg_end := ray_origin + ray_dir.normalized() * 40.0
	for pname in FIXTURE_ORDER:
		if not _fixtures.has(pname) or not _fixtures[pname].visible:
			continue
		var box := get_fixture_aabb_world(pname)
		if box.size.length_squared() < 1e-6:
			continue
		var hit = box.intersects_segment(ray_origin, seg_end)
		if hit != null:
			var d: float = ray_origin.distance_to(hit as Vector3)
			if d < best_dist:
				best_dist = d
				best_name = pname
	return best_name


func _build_gauge_marks() -> void:
	var geometry: Dictionary = rig_data["gauge_geometry"]
	var bounds: Dictionary = _fixtures_meta[GAUGE]["bounds_mm"]
	_gauge_paint = ShaderMaterial.new()
	_gauge_paint.shader = preload("res://scripts/gauge_blades.gdshader")
	_gauge_paint.set_shader_parameter("shoulder", bounds["size_y"] / 2 - geometry["shoulder_y_mm"])
	_gauge_marks = Node3D.new()
	_fixtures[GAUGE].add_child(_gauge_marks)
	_gauge_marks.visible = false
	for i in range(rig_data["gauge_blades_mm"].size()):
		var mark := Label3D.new()
		mark.text = "%.1f" % rig_data["gauge_blades_mm"][i][0]
		mark.font_size = 42
		mark.pixel_size = 0.00022
		mark.outline_size = 0
		mark.basis = Basis(Vector3.RIGHT, Vector3.BACK, Vector3.DOWN)
		mark.position = Vector3(
			geometry["blade_centers_x_mm"][i] - bounds["size_x"] / 2, -0.12,
			(bounds["size_y"] - geometry["shoulder_y_mm"]) / 2
		) * 0.001
		_gauge_marks.add_child(mark)


func approaching() -> bool:
	return opening.has("approach")


func depth_active() -> bool:
	return approaching() and opening["approach"].has("depth_case")


func guard_active() -> bool:
	return approaching() and opening["approach"].has("guard")


func set_gauge_mode(mode: String) -> void:
	if opening.is_empty():
		return
	var had_zone := not zone_mode.is_empty()
	zone_mode = ""
	var previous: Dictionary = opening.get("approach", {})
	if mode == "plan" and previous.is_empty():
		if had_zone:
			select_opening(opening["kind"], opening["index"], opening["blade_index"])
		return
	var view: String = previous.get("view", "top")
	var direction: int = previous.get("guard", {}).get("direction", 1)
	if mode in ["guard", "depth"] and opening.has(mode + "_data"):
		view = "top" if view == mode else mode
		mode = previous.get("mode", "tip" if view == "guard" else "row")
	elif mode == "flip" and guard_active():
		direction *= -1
		mode = previous["mode"]
	elif mode == "find_overlap" and guard_active():
		var target := GuardCheck.next_overlap(opening)
		if target.is_empty():
			return
		for i in range(rig_data["gauge_blades_mm"].size()):
			if rig_data["gauge_blades_mm"][i][0] == target["blade"]:
				select_opening("slots", target["index"], i)
				break
		mode = target["mode"]
	elif mode not in ["plan", "tip", "row"]:
		return
	var active := mode != "plan"
	_locator.visible = not active
	_labels[GAUGE].visible = not active
	_gauge_marks.visible = active
	for mesh in _orig_mats[GAUGE]:
		mesh.material_override = _gauge_paint if active else null
	for part in _fixtures:
		_fixtures[part].visible = part == GAUGE if active else part != FIXTURE_ORDER[0]
	if active:
		_refresh_approach(mode, previous.get("progress", 100), view, direction)
	else:
		opening.erase("approach")
		_fixtures[GAUGE].basis = Basis.IDENTITY
		_apply_layout()
		select_opening(opening["kind"], opening["index"], opening["blade_index"])


func _refresh_approach(mode: String, progress: int, view: String, direction: int) -> void:
	var fit: Dictionary = rig_data["deck_fit_verification"][host_id()]
	opening["approach"] = GaugeApproach.solve(
		fit["preview"], rig_data["gauge_geometry"], rig_data["gauge_blades_mm"], opening, mode, view, direction
	)
	set_gauge_progress(progress)


func set_gauge_progress(progress: int) -> void:
	if not approaching():
		return
	var state: Dictionary = opening["approach"]
	state["progress"] = clampi(progress, 0, 100)
	var start: float = state["geometry"]["start_above_mm"]
	state["above"] = lerpf(start, state["stop"], state["progress"] * 0.01)
	_place_gauge()


func gauge_focus() -> Vector3:
	var center: Vector2 = opening["rect"].get_center()
	var state: Dictionary = opening["approach"]
	if guard_active():
		var pivot: Vector3 = _fixtures[GAUGE].position
		return Vector3(pivot.x, (opening["height"] + 52) * 0.001, pivot.z)
	var middle: float = state["geometry"]["blade_centers_x_mm"][1]
	return Vector3(center.x, opening["height"] + (25 if depth_active() else 40), -center.y + state["anchor"] - middle) * 0.001


func _place_gauge() -> void:
	var state: Dictionary = opening["approach"]
	var gauge: Node3D = _fixtures[GAUGE]
	var bounds: Dictionary = _fixtures_meta[GAUGE]["bounds_mm"]
	var geometry: Dictionary = state["geometry"]
	var length: float = geometry["blade_lengths_mm"][opening["blade_index"]]
	var direction: int = state.get("guard", {}).get("direction", 1)
	_gauge_paint.set_shader_parameter("show_rod", guard_active())
	if guard_active():
		var start: float = opening["guard_data"]["rod"]["start_mm"]
		_gauge_paint.set_shader_parameter("rod_start", start - bounds["size_x"] / 2)
		_gauge_paint.set_shader_parameter("rod_hit", not state["guard"]["hits"].is_empty())
	var touch_x := Vector3(999, 999, 999)
	for i in range(state["blades"].size()):
		var x: float = geometry["blade_centers_x_mm"][i] - bounds["size_x"] / 2
		var touching: bool = state["progress"] == 100 and state["touching"].has(state["blades"][i][0])
		var mark := _gauge_marks.get_child(i) as Label3D
		mark.basis = Basis(Vector3.RIGHT * direction, Vector3.BACK, Vector3.DOWN * direction)
		mark.position.y = (-0.12 if direction > 0 else bounds["size_z"] + 0.12) * 0.001
		mark.modulate = OpeningMap.INK
		if i == opening["blade_index"]:
			_gauge_paint.set_shader_parameter("selected_x", x)
			_gauge_paint.set_shader_parameter("half_span", state["blades"][i][1] / 2)
			mark.modulate = GaugeApproach.SELECTED
		if touching:
			touch_x[i] = x
			mark.modulate = GaugeApproach.CONTACT
	_gauge_paint.set_shader_parameter("touch_x", touch_x)
	var center: Vector2 = opening["rect"].get_center()
	# The GLB pivot is the CAD bounds center in XY, at Z=0. Orient the blade row
	# along deck Y. Turning around the vertical axis also swaps the flat back.
	gauge.basis = Basis(Vector3.FORWARD * direction, Vector3.LEFT * direction, Vector3.UP)
	gauge.position = Vector3(
		state["back"],
		opening["height"] + state["above"] + length + geometry["shoulder_y_mm"] - bounds["size_y"] / 2,
		-center.y + direction * (state["anchor"] - bounds["size_x"] / 2)
	) * 0.001


func set_zone_mode(mode: String) -> void:
	if opening.is_empty() or host_id().is_empty():
		zone_mode = ""
		return
	var fit: Dictionary = rig_data["deck_fit_verification"][host_id()]
	if mode == "grate" and not bool(fit.get("relief_grate", {}).get("present", false)):
		return
	if mode.begins_with("apron_") and not fit.has("roller_aprons"):
		return
	if mode != "" and mode != "apron_rear" and mode != "apron_front" and mode != "grate":
		return
	if approaching():
		set_gauge_mode("plan")
	zone_mode = mode
	if zone_mode.is_empty():
		select_opening(opening["kind"], opening["index"], opening["blade_index"])
		return
	_place_zone_locator(fit)


func _place_zone_locator(fit: Dictionary) -> void:
	if _locator == null:
		return
	_locator.visible = true
	var mat := _locator.material_override as StandardMaterial3D
	var warn: Color = OpeningMap.COLORS["slat"]
	var ok_col: Color = OpeningMap.COLORS["limit"]
	if zone_mode == "grate":
		var gr: Dictionary = fit["relief_grate"]
		var gx: Array = gr["grate_x_mm"]
		var gy: Array = gr["grate_y_mm"]
		var gz: Array = gr["grate_z_mm"]
		var ov := float(gr.get("plenum_overlap_x_mm", 0.0))
		var matched := ZoneFitDiagramScript.grate_dxf_match(gr)
		var col: Color = warn if ov > 0.0 else (ok_col if matched else OpeningMap.GOLD)
		if mat != null:
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.albedo_color = Color(col, 0.36)
		_locator_label.modulate = col
		_locator.position = Vector3((float(gx[0]) + float(gx[1])) * 0.5, float(gz[1]) + 2.0, -(float(gy[0]) + float(gy[1])) * 0.5) * 0.001
		(_locator.mesh as BoxMesh).size = Vector3(float(gx[1]) - float(gx[0]), 6.0, float(gy[1]) - float(gy[0])) * 0.001
		if ov > 0.0:
			_locator_label.text = "Rear grate · %.1f mm plenum overlap\n▼" % ov
		elif matched:
			_locator_label.text = "Rear grate · %d × %.1f mm (DXF match)\n▼" % [
				int(gr["slot_count"]), float(gr["slot_width_x_mm"])
			]
		else:
			_locator_label.text = "Rear grate · %d × %.1f mm\n▼" % [
				int(gr["slot_count"]), float(gr["slot_width_x_mm"])
			]
	else:
		var end := zone_mode.trim_prefix("apron_")
		var e: Dictionary = fit["roller_aprons"][end]
		var rx: Array = e["roller_x_mm"]
		var rz: Array = e["roller_z_mm"]
		var slat_x := float(e["slat_edge_x_mm"])
		var wid := float(fit["usable_deck_width_mm"])
		var ov := float(e.get("solid_overlap_mm", 0.0))
		var is_open := e.get("slat_to_obstacle_gap_mm") == null
		var cor_clr = e.get("slat_corner_clearance_mm", null)
		var wrap_hit := cor_clr != null and float(cor_clr) < 0.0
		var admits := bool(e.get("admits_12mm_probe", true))
		var col: Color = warn if (ov > 0.0 or is_open or wrap_hit) else (ok_col if not admits else OpeningMap.GOLD)
		if mat != null:
			mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			mat.albedo_color = Color(col, 0.36)
		_locator_label.modulate = col
		var x_a := minf(slat_x, float(rx[0])) if end == "rear" else slat_x
		var x_b := slat_x if end == "rear" else maxf(slat_x, float(rx[1]))
		_locator.position = Vector3((x_a + x_b) * 0.5, float(rz[1]) + 4.0, 0.0) * 0.001
		(_locator.mesh as BoxMesh).size = Vector3(maxf(x_b - x_a, 14.0), 8.0, wid) * 0.001
		if ov > 0.0:
			_locator_label.text = "%s apron · %.1f mm OVERLAP\n▼" % [end.capitalize(), ov]
		elif is_open:
			_locator_label.text = "%s roller · OPEN END\n▼" % end.capitalize()
		elif wrap_hit:
			_locator_label.text = "%s apron · SLAT WRAP %.1f mm\n▼" % [end.capitalize(), float(cor_clr)]
		elif not admits:
			_locator_label.text = "%s apron · %.1f mm (< Ø12)\n▼" % [end.capitalize(), float(e["slat_to_obstacle_gap_mm"])]
		else:
			_locator_label.text = "%s end · %.1f mm gap\n▼" % [end.capitalize(), float(e["slat_to_obstacle_gap_mm"])]


func _update_opening(active: bool) -> void:
	if _locator == null:
		return
	var had_zone := not zone_mode.is_empty()
	zone_mode = ""
	if not active and approaching():
		set_gauge_mode("plan")
	_locator.visible = active and not approaching()
	if _fixtures.has(FIXTURE_ORDER[0]):
		_fixtures[FIXTURE_ORDER[0]].visible = not active
	if not active:
		opening = {}
	elif opening.is_empty():
		# Start at the middle drainage slot when present, otherwise a middle seam.
		select_opening("gaps" if _groups["slots"].is_empty() else "slots", -1, 2)
	elif had_zone:
		select_opening(opening["kind"], opening["index"], opening["blade_index"])


func select_opening(kind: String, index: int, blade_index: int) -> void:
	if (not _locator.visible and not approaching()) or not _groups.has(kind) or _groups[kind].is_empty():
		return
	zone_mode = ""
	var mat := _locator.material_override as StandardMaterial3D
	if mat != null:
		mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
		mat.albedo_color = OpeningMap.GOLD
	_locator_label.modulate = OpeningMap.GOLD
	var group: Array = _groups[kind]
	var blades: Array = rig_data["gauge_blades_mm"]
	if blade_index < 0 or blade_index >= blades.size():
		return
	index = floori(group.size() * 0.5) if index == -1 else clampi(index, 0, group.size() - 1)
	var item: Dictionary = group[index]
	var rect: Rect2 = item["rect"]
	var blade: Array = blades[blade_index]
	var previous: Dictionary = opening.get("approach", {})
	opening = {
		"height": item["height"],
		"kind": kind, "index": index, "group": group, "rect": rect, "step": item["step"],
		"blade_index": blade_index, "blade": blade, "relation": OpeningMap.compare(rect, blade),
	}
	var fit: Dictionary = rig_data["deck_fit_verification"][host_id()]
	if kind == "slots" and fit.has("slot_depth"):
		opening["depth_data"] = fit["slot_depth"]
		opening["guard_data"] = fit["guard_check"]
	if not previous.is_empty():
		var view: String = previous["view"] if kind == "slots" else "top"
		var direction: int = previous.get("guard", {}).get("direction", 1)
		_refresh_approach(previous["mode"], previous["progress"], view, direction)
	var center := rect.get_center()
	_locator.position = Vector3(center.x, item["height"], -center.y) * 0.001
	(_locator.mesh as BoxMesh).size = Vector3(rect.size.x, 4, rect.size.y) * 0.001
	_locator_label.text = "%s %d  ·  %.1f mm\n▼" % ["Gap" if kind == "gaps" else "Slot", index + 1, rect.size.x]


func step_opening(delta: int) -> void:
	if not opening.is_empty():
		select_opening(opening["kind"], maxi(0, opening["index"] + delta), opening["blade_index"])


func set_protocol(index: int) -> void:
	var rows: Array = rig_data.get("ctp_protocol_matrix", [])
	if host_id().is_empty() or index < 0 or index >= rows.size():
		return
	protocol_index = index
	selected_fixture_name = ""
	_update_opening(rows[index]["test_id"] == "CTP-02")
	_highlight(rows[index]["by_machine"][host_id()]["rig_fixtures"])


func set_selected_fixture(pname: String) -> void:
	protocol_index = -1
	selected_fixture_name = pname if _fixtures.has(pname) else ""
	_update_opening(not host_id().is_empty() and selected_fixture_name == GAUGE)
	_highlight([selected_fixture_name])


func _highlight(names: Array) -> void:
	for fname in _orig_mats.keys():
		var mats: Dictionary = _orig_mats[fname]
		var is_sel: bool = fname in names
		for mi in mats.keys():
			if not is_instance_valid(mi):
				continue
			var orig: Material = mats[mi]
			if is_sel and orig is StandardMaterial3D:
				var hi := (orig as StandardMaterial3D).duplicate() as StandardMaterial3D
				hi.emission_enabled = true
				hi.emission = Color(0.18, 0.85, 1.0)
				hi.emission_energy_multiplier = 0.38
				mi.set_surface_override_material(0, hi)
			else:
				mi.set_surface_override_material(0, orig)
		if _labels.has(fname):
			var lbl: Label3D = _labels[fname]
			lbl.modulate = Color(1.0, 0.88, 0.28, 1.0) if is_sel else Color(0.45, 0.90, 0.98, 1.0)
