extends SceneTree
## Graphical smoke test & screenshot capture script for Godot 4.7.2 (run under xvfb-run + opengl3).
## Saves 4 showcase screenshots into ../renders/ to verify visual layout, HUD legibility,
## Showroom array, exploded/cutaway mode, and D03 large-dog out-of-envelope warning.

var _main: Node = null
var _frame: int = 0
var _renders_dir: String = ""


func _init() -> void:
	_renders_dir = ProjectSettings.globalize_path("res://../renders")
	var packed := load("res://scenes/main.tscn") as PackedScene
	if packed == null:
		printerr("FAIL: Could not load res://scenes/main.tscn")
		quit(1)
		return
	_main = packed.instantiate()
	root.add_child(_main)


func _process(_dt: float) -> bool:
	_frame += 1
	if _main == null:
		return false

	# Shot 1: 6-Machine Showroom panoramic view
	if _frame == 4:
		_main.set_showroom_mode(true, true)
		_main._cycle.request_phase("WALK")
	elif _frame == 9:
		_save_shot("godot_showroom.png")

	# Shot 2: D02 Home Flagship active walk + negative-pressure cyan airflow capture
	elif _frame == 11:
		_main.set_showroom_mode(false, true)
		_main.select_machine("d02", true)
		_main.set_dog_size("medium_22kg")
		_main.set_exploded(0.0)
		_main.set_cutaway(false)
		_main._cycle.request_phase("WALK")
	elif _frame == 17:
		_save_shot("godot_d02_walk.png")

	# Shot 3: D02 Exploded + X-Ray Frame Cutaway during Wash & Dry
	elif _frame == 19:
		_main._cycle.set_auto_cycle(false)
		_main.set_exploded(0.75)
		_main.set_cutaway(true)
		_main._cycle.request_phase("WASH_AND_DRY")
		_main._sync_hud()
	elif _frame == 25:
		_save_shot("godot_d02_exploded.png")

	# Shot 4: D03 Wall-Mount Fold-Away with Large (38 kg) OUT_OF_ENVELOPE red wireframe + odor fan fault
	elif _frame == 27:
		_main._cycle.set_auto_cycle(false)
		_main.set_exploded(0.0)
		_main.set_cutaway(false)
		_main.select_machine("d03", true)
		_main.set_dog_size("large_38kg")
		_main._cycle.set_fault("odor_fan_off", true)
		_main._cycle.request_phase("POTTY_PAUSE")
		for _i in range(25):
			_main._cycle.step(0.1)
		_main._sync_hud()
	elif _frame == 34:
		_save_shot("godot_d03_large_warning.png")
		print("GODOT CAPTURE VIEWS PASS: saved 4 screenshots.")
		quit(0)

	return false


func _save_shot(filename: String) -> void:
	var img := root.get_viewport().get_texture().get_image()
	var out_path := _renders_dir.path_join(filename)
	var err := img.save_png(out_path)
	if err != OK:
		printerr("FAIL: save_png failed for %s (err=%d)" % [out_path, err])
		quit(1)
	else:
		print("Captured %s (%dx%d)" % [filename, img.get_width(), img.get_height()])
