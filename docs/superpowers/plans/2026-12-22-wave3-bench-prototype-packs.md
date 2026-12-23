# Wave 3 Implementation Plan — `D02` & `D05` Deep Bench-Prototype Engineering Packs & `CTP-01`–`CTP-06` Test-Rig CAD

> **Archive Note:** Approved and executed in Wave 3 on `main` (personal hobby/learning concept study, `simulation_only: true`, `hardware_status: "unmeasured"`).

## Goal Description

Elevate the two Tier A track champions (`D02` Under-Deck Washdown Belt and `D05` Zero-Electronics Passive Gravity-Slat Unit) to reconciled bench-prototype engineering packages with a parametric OpenSCAD `CTP-01`–`CTP-06` bench qualification test-rig kit requiring zero live dogs:

1. **Wave 2 Deferred Minor Cleanup (7 items):** Stricter `sub_bom.py` `scad_part`/bool/category checks, targeted mass-drift unit test, `ARC` entity parsing in `dxf_packs.py`, `d05_plates.scad` fail-closed CAD test, explicit Godot `D05` passive notice & odor-decay checks, consistent `D06` `240 V AC commercial` safety-wiring wording, and archived Wave 2 plan cleanup.
2. **Closed-Form `D02` & `D05` Bench-Prototype Engine (`src/dog_machines/bench_pack.py`):**
   - `12` worst-case & 3-sigma RSS 1D tolerance stack-ups (`TS-D02-01..06`, `TS-D05-01..06`).
   - `45 kg` dynamic `2g` canine trot slat-bending screening (rejecting unsupported full-width slats in favor of twin under-belt glide rails), drum-shaft bending, ISO 281 bearing life, and lateral tip stability.
   - Fastener joint stress/torque schedules (`FJ-D02-01..05`, `FJ-D05-01..05`) + zero-currency CSV cut & fastener schedules (`fabrication/{d02,d05}/*_cut_and_fastener_schedule.csv`).
   - `D02` 24 V STO stopping budget + `55 CFM` sump ACH / inward face velocity / `1.8 kg` carbon EBCT screening vs. `D05` `0 W` C110 copper eddy-current thermal rise + `150 N` POM-C pedal-latch shear/bearing lockout + passive siphon/charcoal barrier analysis.
3. **Parametric OpenSCAD `CTP-01`–`CTP-06` Bench Test-Rig Kit (`cad/test_rig/ctp_test_rig.scad`, `src/dog_machines/test_rig.py`):**
   - `6` modular zero-live-dog qualification fixtures (`occupancy_dummy_ballast_cradle`, `paw_pinch_go_nogo_gauge`, `sto_drop_timer_mount`, `pedal_abuse_load_adapter`, `thermal_and_splash_probe_bracket`, `smoke_tracer_plenum_shroud`), packed into `godot/assets/models/ctp_test_rig.glb`, rendered to `renders/ctp_test_rig.png`, verified for `D02`/`D05` deck fit, zero floor clips, and zero overlaps (`machines/ctp-test-rig-summary.json`, `docs/CTP_BENCH_TEST_RIG.md`).
4. **Hardened CI & Direct Push to `main`:** Wire `bench_pack --check`, `test_rig --check`, and `tests/cad/test_ctp_test_rig.py` into `.github/workflows/cad-and-godot-ci.yml`, run full verification + fresh whole-branch review, fix Critical/Important findings via RED→GREEN, and push to `origin/main`.
