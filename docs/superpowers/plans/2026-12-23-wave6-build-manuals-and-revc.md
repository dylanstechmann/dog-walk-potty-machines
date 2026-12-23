# Wave 6A Plan — `D02` & `D05` Build & Wiring Manuals, Shop Checklists & Rev C Closures

## Goal

Elevate both Tier A champions (`D02` Automated Home Flagship and `D05` Zero-Electronics Passive Champion) from analytical bench-prototype packages into **complete, fail-closed step-by-step build manuals, point-to-point wiring harness / mechanical rigging schedules, vector SVG diagrams, and printable `CTP-01`–`CTP-06` unmanned shop checklists** generated directly from the tracked JSON ledgers (`src/dog_machines/build_manual.py`), while closing all 7 Wave 5A Rev C CAD/DXF/STL/intake/Godot minors.

## Honest Status Boundary

All generated build manuals, DIN terminal block maps, wiring harness schedules, mechanical linkage schedules, and printable shop checklists strictly retain:
- `simulation_only: true`
- `physical_operation_authorized: false`
- `manufacturing_release: false`
- `human_review_required: true`
- `veterinary_or_animal_tested: false`
- `hardware_status: "unmeasured"`, `bench_measurements: []`
- Zero currency/pricing strings and zero host paths.

## Scope & Deliverables

1. **Task 1 — Rev C Closures of All 7 Wave 5A Minors:**
   - `D02`: Align 3D `d02_waste_drawer` datum (`Z = 36..116 mm`) to `d02_side_chassis_plate.dxf` drawer bay (`Y = -64`, `Z = 34..118 mm`), extend rail crossbars to `W - 72` (`648 mm`), update `MACHINE_PART_PIVOTS_MM["d02"]["waste_drawer"]` to `(-340.0, 0.0, 76.0)`, and refresh `TS-D02-04` wording.
   - `D05`: Add twin transverse glide-rail tie-bars at `X = -125, +545`, `Z = 174 mm` (`cube([20, 588, 16])`) strictly between upper (`Z >= 196`) and lower (`Z <= 135`) belt runs; tighten `d05_weight_interlock_latch.dxf` outer corner radius from `r = 10` to `r = 4`.
   - Printables: Start `d02_wash_nozzle_manifold_block` jet bores at `Z = 11 mm` to achieve `degenerate_triangle_count == 0` across all 8 STLs, enforce `== 0` in `printable_stls.py` & `tests/unit/test_printable_stls.py`, and document the `14 mm` FDM vs `10 mm` CNC latch clevis-width fit note.
   - Tooling & Godot: Preload shared manifests in `bench_intake.py` (`--check` `< 1 s`), return distinct CLI exit codes (`0` = `PASS`, `2` = `FAIL`, `3` = `INCOMPLETE`), document `D02`'s `50.0 mm` stop-distance cap vs `21.6 mm` analytical prediction, and widen `CTP` badge spacing in `godot/scripts/test_rig_viewer.gd`.
2. **Task 2 — Zero-Dependency Build Manual, Wiring/Linkage & Shop Checklist Generator (`src/dog_machines/build_manual.py`):**
   - `BUILD_MANUAL_SCHEMA` in `src/dog_machines/schemas.py`.
   - Generates & validates `machines/{d02,d05}/build-manual.json`, `docs/manuals/d02_harness_diagram.svg`, `docs/manuals/d05_linkage_diagram.svg`, `docs/D02_BUILD_AND_WIRING_MANUAL.md`, `docs/D05_BUILD_AND_WIRING_MANUAL.md`, `docs/D02_SHOP_CHECKLIST.md`, and `docs/D05_SHOP_CHECKLIST.md`.
   - Enforces fail-closed 1:1 `safety-wiring.json` net coverage, `D05` `electrical_wire_count == 0`, zero `MCU1` access to `KSAFE1`/`TB3`, `WASH_V` strictly downstream of `TFUSE1`, AWG ampacity `>= 1.25×` load and `>=` branch fuse rating, exact `FJ-D02-01..05` / `FJ-D05-01..05` torque parity, and zero SVG box overlaps (`tests/unit/test_build_manual.py`).
3. **Task 3 — CI Integration, Documentation & Refreshed Renders:**
   - Add `dog_machines.build_manual --check` to `.github/workflows/cad-and-godot-ci.yml` (`10` parity checks).
   - Update `README.md` with Wave 6 section and refreshed `10`-validator verification snippet.
   - Recapture and visually verify updated `D02`/`D05` OpenSCAD & Godot 4.7.2 renders.
4. **Task 4 — Whole-Branch Code Review, Single RED->GREEN Fix Pass & Push to `main`:**
   - Fresh-context whole-branch review across `df2c83b..HEAD`, resolve all Critical/Important findings via RED->GREEN in one pass, push to `origin/main`, and verify all 3 GitHub Actions CI jobs green.

## Verification

- `PYTHONPATH=src python3 -m unittest discover -s tests/unit -v`
- All 10 `python3 -m dog_machines.<module> --check` parity validators
- `PYTHONPATH=src python3 -m unittest discover -s tests/cad -v`
- Clean-cache Godot 4.7.2 headless verification (`rm -rf godot/.godot && godot --headless --audio-driver Dummy --path godot --script res://scripts/headless_verify.gd`)
