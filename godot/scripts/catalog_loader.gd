class_name CatalogLoader
extends Object
## Runtime loader for res://data/catalog.json and OpenSCAD-built .glb models via GLTFDocument.
## Uses append_from_buffer(FileAccess.get_file_as_bytes) so models load both on clean clones
## (no .godot/ import cache) and inside exported .pck builds.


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
	var bytes := FileAccess.get_file_as_bytes(res_path)
	if bytes.is_empty():
		var abs_path := ProjectSettings.globalize_path(res_path)
		bytes = FileAccess.get_file_as_bytes(abs_path)
	if bytes.is_empty():
		push_error("CatalogLoader: GLB missing or unreadable at %s" % res_path)
		return null
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_buffer(bytes, "", state)
	if err != OK:
		push_error("CatalogLoader: GLTFDocument.append_from_buffer failed for %s (err=%d)" % [res_path, err])
		return null
	var root := doc.generate_scene(state)
	if root == null or not (root is Node3D):
		push_error("CatalogLoader: generate_scene returned invalid root for %s" % res_path)
		return null
	return root as Node3D
