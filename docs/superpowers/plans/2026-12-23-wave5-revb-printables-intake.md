# Wave 5A Plan Archive — `D02` & `D05` Rev B CAD/DXF Redline Closure, Desktop-FDM Printable STL Pack & `CTP-01`–`CTP-06` Bench-Measurement Intake CLI

## Scope & Honest Framing

Personal hobby and learning project study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). Zero third-party Python dependencies (stock Python 3.11+ stdlib only), zero currency/pricing strings, zero host paths, and clean-clone `.pck`-safe Godot 4.7.2 execution.

## Deliverables

1. **`D02` & `D05` Rev B CAD & 2D DXF Redline Closure:**
   - `cad/machines/d02_underdeck_washdown.scad` & `cad/dxf/d02_plates.scad`: twin 304 SS / UHMW under-belt glide rails (`186.7 mm` clear span), forward stainless suction baffle (`X > -120 mm`), exact `1118.0 mm` 2D/3D drum-bore spacing (`X = -494, +624; Y = +77`), and `80 mm` HDPE drawer height (`TS-D02-04`).
   - `cad/machines/d05_passive_gravity_slat.scad` & `cad/dxf/d05_plates.scad`: twin curved POM-C under-slat glide rails (`180 mm` clear span), keyed `Ø90 mm` steel stop collar (`Z = 152 mm`, matching updated `scad_pipeline.py` pivot), `Ø42 mm` flanged steel H7 sleeve bores + `Y = +32` rotary shaft bore, reinforced `16 mm` (`>= 14 mm`) POM-C latch neck, outboard foot treadle, and ventilated slotted flywheel shroud inside `<= 680 mm` width.
   - `src/dog_machines/bench_pack.py`: `cad_revision: "rev_b"` + `rev_b_redline_closures` ledger across `D02` and `D05`.
2. **8-Part Desktop-FDM 3D-Printable STL Pack (`<= 250 × 210 × 210 mm`):**
   - `cad/printables/d02_d05_printables.scad` & `src/dog_machines/printable_stls.py`: 8 single-connected-body (`connected_components == 1`), `Z = 0` seated binary STLs (`fabrication/printables/*.stl`), `machines/printable-stl-pack.json`, `docs/PRINTABLE_STL_PACK.md`, `renders/printable_stls_kit.png`, plus unit & non-mutating OpenSCAD CAD tests.
3. **Fail-Closed `CTP-01`–`CTP-06` Bench-Measurement Intake & Grading CLI:**
   - `src/dog_machines/bench_intake.py`, `bench_logs/{d02,d05}_ctp_template.json`, `docs/BENCH_MEASUREMENT_INTAKE.md`, `tests/unit/test_bench_intake.py`: generates blank threshold-synced templates, strictly validates finite values / metadata / `zero_live_dogs_confirmed: true` / untampered thresholds, and grades `PASS`/`FAIL`/`INCOMPLETE` without authorizing physical or live-dog operation.
4. **Wave 4 Deferred Godot & Unit-Test Minors + CI Integration:**
   - `godot/scripts/{main,test_rig_viewer,telemetry_graph,fluid_visualizer,headless_verify}.gd`, `tests/unit/test_schemas_and_home_fit.py`, `.github/workflows/cad-and-godot-ci.yml`, `README.md`, and refreshed `1280×720` Godot renders.
