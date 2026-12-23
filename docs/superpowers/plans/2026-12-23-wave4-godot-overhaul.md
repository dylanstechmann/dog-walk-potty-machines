# Wave 4 Plan Archive — Interactive Godot 4.7.2 Simulator Overhaul & `CTP-01`–`CTP-06` Bench-Rig Mode

## Scope & Honest Framing

Personal hobby and learning project study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`). Zero third-party Python dependencies (stock Python 3.11+ stdlib only) and clean-clone `.pck`-safe Godot 4.7.2 loading (strict `preload("res://scripts/...")` references and runtime `GLTFDocument` `.glb` buffer loading).

## Deliverables

1. **Enriched Godot Engineering Catalog (`src/dog_machines/home_fit.py` → `godot/data/catalog.json`):**
   - `part_inspector` mapping all 8 OpenSCAD nodes (`frame`, `belt`, `potty_gate`, `waste_drawer`, `wash_bar`, `odor_fan`, `safety_guard`, `dog_proxy`) across `D01`–`D06` to reconciled sub-BOM masses, component lists, DXF plate references (`D02`/`D05`), zero-software Hardware-STO safety cutoff paths, and `CTP-01`–`CTP-06` protocol links.
   - `power_profile_w` per machine (`0.0 W` on `D05`; `173.2 W` walk / `225.0 W` wash peak `<= 288 W` PSU on `D02`).
   - Top-level `ctp_test_rig` manifest linking `res://assets/models/ctp_test_rig.glb`, all 6 qualification fixtures, and `D02`/`D05` deck-fit clearances.
2. **Live Power Model, Rolling Telemetry History, Articulated Dog Rig & Fluid Visualizer:**
   - `godot/scripts/cycle_controller.gd`: real-time phase/interlock/fault-coupled `power_draw_w` + 120-sample (30 s) rolling `odor_history`, `power_history`, and `interlock_history`.
   - `godot/scripts/dog_animator.gd`: 4-leg articulated procedural dog scaled to `small_8kg`, `medium_22kg`, and `large_38kg` with diagonal trot gait (`WALK`), rear-squat posture (`POTTY_PAUSE`), smooth deck exit on unoccupied wash phases, and immediate planted-stance halt on `FAULT_STOP`.
   - `godot/scripts/fluid_visualizer.gd`: pooled software-GL-safe warm-rinse spray droplets, horizontal air-knife streaks, and rear relief drainage cues with instantaneous STO interlock cutoff.
3. **`CTP-01`–`CTP-06` Bench Test-Rig Mode & Clickable 3D Subassembly Inspector:**
   - `godot/scripts/test_rig_viewer.gd`: loads `ctp_test_rig.glb` in `standalone`, `d02_overlay`, and `d05_overlay` layouts with floating 3D `CTP` badges, ray-picking, and cyan highlight.
   - `godot/scripts/machine_rig.gd`: live world-space per-part AABB ray-picking, composable cyan selection tint + X-ray frame cutaway, and clean handoff between `DogAnimator` (`exploded < 0.20`) and OpenSCAD `dog_proxy` (`exploded >= 0.20`).
4. **Native `_draw()` Sparklines, Scrollable Right HUD, Integration, Verification & Renders:**
   - `godot/scripts/telemetry_graph.gd`: native vector dual-trace Odor (`0–40 ppm`) & Power (`0–PSU W`) sparkline with `10 ppm` dashed guide and crimson STO-halt bands.
   - `godot/scripts/hud_controller.gd`, `godot/scripts/main.gd`, `godot/scripts/camera_rig.gd`, `godot/scenes/main.tscn`: `Test Rig (T)` toggle, layout selector (`6-Part Kit` / `Fit on D02` / `Fit on D05`), clickable part/fixture BOM & STO Inspector (`Esc` to clear), and expanded `headless_verify.gd` + 6 `1280×720` renders in `capture_views.gd`.

## Verification Gates

- `PYTHONPATH=src python3 -u -m unittest discover -s tests/unit -v` (20+ tests passing)
- All 7 parity validators (`ledger`, `home_fit`, `sub_bom`, `safety_wiring`, `dxf_packs`, `bench_pack`, `test_rig` with `--check`)
- Clean-cache `rm -rf godot/.godot && godot --headless --audio-driver Dummy --path godot --script res://scripts/headless_verify.gd`
- Graphical 6-shot `capture_views.gd` capture + visual pixel inspection of all 6 PNGs
- Tracked-file host-path & currency hygiene scan (`git ls-files`)
- Fresh-context whole-branch code review, single RED→GREEN fix pass for Critical/Important findings, and green GitHub Actions CI.
