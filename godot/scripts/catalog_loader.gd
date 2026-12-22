class_name CatalogLoader
extends Object
## Runtime loader for res://data/catalog.json and OpenSCAD-built .glb models via GLTFDocument.
## Loads directly from disk without requiring pre-baked .godot/ import cache.


static func load_catalog(res_path: String = "res://data/catalog.json") -> Dictionary:
	var file := FileAccess.open(res_path, FileAccess.READ)
	if file == null:
		push_error("CatalogLoader: unable to open %s (err=%d)" % [res_path, FileAccess.get_open_error()])
		return {}
	var text := file.get_as_text()
	file.close()
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("CatalogLoader: invalid JSON root in %s" % res_path)
		return {}
	return parsed


static func load_glb_scene(res_path: String) -> Node3D:
	var abs_path := ProjectSettings.globalize_path(res_path)
	if not FileAccess.file_exists(res_path) and not FileAccess.file_exists(abs_path):
		push_error("CatalogLoader: GLB missing at %s" % abs_path)
		return null
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(abs_path, state)
	if err != OK:
		push_error("CatalogLoader: GLTFDocument.append_from_file failed for %s (err=%d)" % [abs_path, err])
		return null
	var root := doc.generate_scene(state)
	if root == null or not (root is Node3D):
		push_error("CatalogLoader: generate_scene returned invalid root for %s" % abs_path)
		return null
	return root as Node3D
