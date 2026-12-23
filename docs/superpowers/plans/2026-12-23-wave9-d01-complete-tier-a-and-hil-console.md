# Wave 9A: Complete Tier A Digital Thread (`D01`) & Interactive Godot Safety HIL Console Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native inline execution) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the full engineering digital thread for all **4/4 Tier A residential concepts** by closing `D01` Rear Potty-Dock Slat-Mill (`Rev C` CAD, `6` CNC/laser DXFs -> `24` tracked DXFs, stock sheet nesting, closed-form bench pack, blank `CTP-01`–`CTP-06` intake, `4` desktop-FDM printables -> `16`-part `4 × 4` platter, `22`-wire build/wiring manual, and `3` new `1 ms` HIL scenarios -> `14/14` `ALL_14_SIMULATED_PASS`), add an interactive **Live Safety HIL Waveform & Fault-Injection Console (`Key H`)** to Godot 4.7.2 with synchronized 3D machine/fold playback, and resolve all `4` Wave 8A deferred minors.

**Architecture:** All `D01` fabrication, analytical, wiring, and `1 ms` HIL modules extend the existing zero-dependency `src/dog_machines/` fail-closed pipeline with zero new external packages or CI jobs. `home_fit.py` embeds the complete `14`-scenario `safety_hil` report (including channel schemas and `trace_samples`) plus `D01`'s `7`-stage Build Guide and `16`-part printable platter into `godot/data/catalog.json`, consumed by a new native `_draw()` oscilloscope widget (`godot/scripts/hil_console_panel.gd`) and synchronized 3D stage controls in `main.gd` / `machine_rig.gd`.

**Tech Stack:** OpenSCAD (3D + 2D DXF + binary STL), stock Python 3 (`unittest`, `src/dog_machines/*`, zero third-party deps), Godot 4.7.2 (GDScript, `GLTFDocument`, native `_draw()` vector charts), GitHub Actions CI.

**Spec / Context:** Builds directly on verified `origin/main` (`b094683`, Wave 8A complete, CI `51438198437` 3/3 PASS) and the existing `D01` baseline ledgers (`machines/d01/profile.json`, `machines/d01/sub-bom.json`, `machines/d01/safety-wiring.json`, `cad/machines/d01_rear_dock_mill.scad`).

---

## User Review Required

> [!IMPORTANT]
> **Scope Confirmation & Alternatives:**
> - **Proposed Wave 9A (this plan):** Completes **4/4 Tier A Home Champions** (`D01`, `D02`, `D03`, `D05`) end-to-end, ships the interactive Godot **Live Safety HIL Waveform Console (`Key H`)** with synchronized 3D stage & `D03` fold playback, and closes all 4 Wave 8A deferred minors cleanly.
> - **Alternative directions available if you prefer to pivot before approving:**
>   1. *Tier B Booth Track:* Instead of finishing `D01`, add full engineering packs for `D04` Negative-Pressure Carbon Pod Booth (`Tier B`, acoustic & enclosed-booth thermal/headroom study).
>   2. *`D03` Cabinet-Recess Redesign:* Redesign `D03` with hinged flip-down front legs to bring stowed depth strictly `<= 280 mm` (removing the floor-leg footprint protrusion noted in Wave 8A).
> - **Honest Status Boundary:** Every generated CAD plate, printable STL, bench pack, build manual, shop checklist, and `14/14` HIL simulation remains strictly `simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, and `hardware_status: "unmeasured"`.

---

## Global Constraints

- **Personal hobby framing (`/workspace/AGENTS.md`):** Keep AI-assisted development visible in public overviews; credit software/methods honestly; zero employment pitches, resume bullets, or solo-authorship claims.
- **Zero third-party Python dependencies:** All `src/dog_machines/` modules and `tests/` run on stock Python 3 stdlib only.
- **Strict honest status boundary:** Every JSON/Markdown/SVG artifact must preserve `simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`, zero currency strings (`validate_no_currency`), and zero host paths (`validate_no_host_paths`).
- **Deterministic binary/text parity:** All `12` `--check` CLIs in `.github/workflows/cad-and-godot-ci.yml` must pass cleanly from fresh checkouts; binary STLs use order-independent triangle-geometry comparison (`_stl_geometry_matches`) to prevent non-deterministic diff churn.
- **Godot 4.7.2 clean-cache headless compatibility:** `headless_verify.gd` and `capture_views.gd` must pass without `.godot/` import caches, zero GDScript errors, and crisp `1280 × 720` layouts with zero HUD clipping or overlaps.

## Review Focus

1. **`HIL-10` 3D kinematic playback & fold/explode mutual exclusion:** Scrubbing `HIL-10` (`0% -> 100%`) in HIL Console mode must smoothly animate `D03`'s hinged deck (`0° -> +88°`) and outboard `STRUT1` struts from `trace_samples`, exiting HIL Console must reset `D03` fold to `0°` and restore the saved live cycle, and while `deck_folded` is active in live mode, attempting to adjust `exploded_amount` (`Key E` or slider) must stay locked at `0.0` (pinned in Task 4 `headless_verify.gd`).
2. **`D01` `TFUSE1` non-shared DIN terminals & dual-channel STO isolation:** `machines/d01/build-manual.json` must assign distinct DIN terminals to `TFUSE1` IN (`TB4:3`) and `TFUSE1` OUT (`TB4:4`), route `PAW1` on BOTH STO channels (`S12` & `S22`), and fail closed if `MCU1` touches `KSAFE1` or `TB3` (pinned in Task 3 `tests/unit/test_build_manual.py`).
3. **Full estimated `<text>` bounding-box containment & non-overlap across all 4 harness/linkage SVGs (`D01`, `D02`, `D03`, `D05`):** `_check_svg_no_box_overlap` must compute full `<text>` bboxes accounting for `font-size`, character count, and `text-anchor`, rejecting any label extending past `viewBox` or overlapping another `<text>` (pinned in Task 3 `tests/unit/test_build_manual.py`).
4. **`HILConsolePanel` edge inputs & rapid scenario switching:** Passing out-of-range progress (`-0.5`, `1.5`), switching between `ms`-axis (`HIL-01`) and `s`-axis (`HIL-08`, `HIL-10`) traces, or rendering `0`/`1`-sample traces must clamp safely with zero division-by-zero or NaN coordinates (pinned in Task 4 `headless_verify.gd`).
5. **`16`-part `4 × 4` FDM platter spacing, single-body topology & zero degenerate triangles:** All `16` STLs (`D01`+`D02`+`D03`+`D05`) must fit `<= 250 × 210 × 210 mm`, sit at `Z_min == 0.0`, have `1` connected component, `0` degenerate triangles, and maintain `>= 20 mm` XY separation on the `4 × 4` platter (`printable_stls_kit.glb`) with zero spurious binary diffs on rebuild (pinned in Task 2 `tests/unit/test_printable_stls.py` & `tests/cad/test_printable_stls.py`).

---

## Architecture Overview

```mermaid
flowchart LR
    D01CAD["cad/machines/d01_rear_dock_mill.scad (Rev C)<br/>cad/dxf/d01_plates.scad (6 DXFs)<br/>cad/printables/d01_printables.scad (4 STLs)"] --> PIPE["src/dog_machines/<br/>dxf_packs · sheet_nesting · bench_pack<br/>bench_intake · printable_stls · build_manual"]
    PIPE --> HIL["src/dog_machines/safety_hil.py<br/>14 Scenarios (HIL-01..14)<br/>D01/D02/D03/D05 + Trace Series"]
    PIPE --> HF["src/dog_machines/home_fit.py<br/>godot/data/catalog.json"]
    HIL --> HF
    HF --> GODOT["Godot 4.7.2 Simulator<br/>Key H: HILConsolePanel (_draw())<br/>Key B: D01/D02/D03/D05 Build Guide<br/>Key P: 16-Part 4x4 FDM Platter"]
```

---

### Task 1: `D01` Rev C CAD Glide-Rail Closure, 6-Plate CNC/Laser DXF Pack (`24` Total) & `D01` Stock Sheet Nesting

**Files:**
- Modify: `cad/machines/d01_rear_dock_mill.scad` (add twin contoured under-slat POM-C glide rails + transverse tie-bars + front riser pedestals inside `d01_frame()`)
- Create: `cad/dxf/d01_plates.scad` (`6` parametric 2D plates for `D01`)
- Modify: `src/dog_machines/dxf_packs.py` (`DXF_PACK_MACHINES = ("d01", "d02", "d03", "d05")`, add `d01` catalog entry & cut-sheet/dossier rendering)
- Modify: `src/dog_machines/sheet_nesting.py` (`NESTING_MACHINES = ("d01", "d02", "d03", "d05")`, add `6` `D01` commercial stock sheets in `STOCK_CATALOG`)
- Generate: `godot/assets/models/d01.glb`, `renders/d01.png`, `fabrication/d01/dxf/*.dxf` (`6` DXFs), `machines/d01/dxf-pack.json`, `docs/fabrication/d01_cut_sheet.svg`, `machines/d01/sheet-nesting.json`, `docs/nesting/d01_stock_nesting.svg`, updated `docs/D02_D05_ENGINEERING_PACKS.md` & `docs/D02_D05_STOCK_NESTING.md` (covering all 4 Tier A units `D01`/`D02`/`D03`/`D05`)
- Test: `tests/cad/test_scad_d01_d03.py`, `tests/cad/test_dxf_packs.py`, `tests/unit/test_sheet_nesting.py`

**Interfaces:**
- Consumes: `machines/d01/profile.json`, `machines/d01/sub-bom.json`, `machines/d01/safety-wiring.json`
- Produces:
  - `DXF_PACK_MACHINES = ("d01", "d02", "d03", "d05")` (`24` DXFs across all 4 Tier A units)
  - `machines/d01/dxf-pack.json` with exact `6` plates: `d01_chassis_side_rail_plate` (`1484×196×6 mm` 6061-T6, qty 2, 13 loops), `d01_rear_sump_funnel_blank` (`560×360×2 mm` 304 SS, qty 1, 10 loops), `d01_rear_potty_relief_grate` (`548×320×3 mm` 304 SS, qty 1, 11 loops), `d01_carbon_plenum_baffle` (`320×260×3 mm` 5052, qty 1, 10 loops, `Ø180 mm` port), `d01_tpe_birch_slat_core` (`560×38.5×12 mm` sealed birch, qty 20, 5 loops), `d01_rear_splash_guard_panel` (`600×460×6 mm` polycarbonate, qty 2, 7 loops)
  - `machines/d01/sheet-nesting.json` (`6` commercial stock sheets, `27` placed plate instances, `0` overlaps/margin violations)

- [ ] **Step 1: Write failing CAD & unit tests for `D01` DXFs & stock nesting**
  - Update `tests/cad/test_dxf_packs.py` to assert `DXF_PACK_MACHINES == ("d01", "d02", "d03", "d05")`, all `6` `D01` DXFs exist with `open_endpoint_count == 0` and `retracing_segment_count == 0`, and `d01_carbon_plenum_baffle.dxf` matches the `Ø180 mm` intake port.
  - Update `tests/unit/test_sheet_nesting.py` to assert `NESTING_MACHINES == ("d01", "d02", "d03", "d05")`, `d01` nests all `27` instances onto `6` sheets with zero kerf/margin violations, and tamper checks fail closed on `d01`.
  - Update `tests/cad/test_scad_d01_d03.py` to confirm `d01_frame()` retains exact `1520 × 700 × 960 mm` bounds with the Rev C under-slat glide rails inside `INNER_W = 560 mm`.

- [ ] **Step 2: Run tests to verify they fail**
  - Run: `PYTHONPATH=src python3 -m unittest tests/unit/test_sheet_nesting.py tests/cad/test_dxf_packs.py -v`
  - Expected: FAIL (`DXF_PACK_MACHINES` / `NESTING_MACHINES` lack `"d01"`, missing `cad/dxf/d01_plates.scad`).

- [ ] **Step 3: Implement `D01` Rev C glide rails, `cad/dxf/d01_plates.scad`, `dxf_packs.py` & `sheet_nesting.py`**
  - In `cad/machines/d01_rear_dock_mill.scad` (`d01_frame()`): add twin transverse 6061-T6 tie-bars at `X = -125, +545`, `Z = 184` (`20 × 560 × 16 mm`, clearing `d01_belt()` side shrouds at `|Y| = 283..297 mm` and return slats `Z <= 143.6 mm`), front tie-bar riser pedestals (`X = 545, Y = ±93.35, Z = 197`, `20 × 20 × 18 mm`), and twin contoured POM-C glide rails (`Y = ±93.35 mm`, `186.7 mm` clear span, `13` hulled segments `x = -130..+546`, `z = 198 + 20 * pow(max(0, (u - 0.55)/0.45), 2)`).
  - Create `cad/dxf/d01_plates.scad` with all `6` closed-contour 2D modules (no zero-kerf slits, `$fn = 24`).
  - Update `src/dog_machines/dxf_packs.py` and `src/dog_machines/sheet_nesting.py` to add `"d01"` to `DXF_PACK_MACHINES`, `DXF_PLATE_CATALOG`, `NESTING_MACHINES`, and `STOCK_CATALOG`.
  - Rebuild `d01.glb` & `renders/d01.png` (`python3 -m dog_machines.scad_pipeline --machines d01`), export `D01` DXFs (`python3 -m dog_machines.dxf_packs --build`), and generate nesting (`python3 -m dog_machines.sheet_nesting --build`).

- [ ] **Step 4: Run tests & validators to verify PASS**
  - Run: `PYTHONPATH=src python3 -m dog_machines.dxf_packs --check && PYTHONPATH=src python3 -m dog_machines.sheet_nesting --check && PYTHONPATH=src python3 -m unittest tests/cad/test_scad_d01_d03.py tests/cad/test_dxf_packs.py tests/unit/test_sheet_nesting.py -v`
  - Expected: PASS (`24` verified DXFs, `D01`/`D02`/`D03`/`D05` nesting parity PASS).

- [ ] **Step 5: Commit Task 1**
  - Commit `D01` Rev C CAD, DXFs, and sheet nesting.

---

### Task 2: `D01` Bench Pack (incl. Minor #3), Blank `CTP-01`–`CTP-06` Intake & `4` `D01` Printables (`16`-Part `4 × 4` Platter + Minor #1 Albedo)

**Files:**
- Modify: `src/dog_machines/bench_pack.py` (`BENCH_PACK_MACHINES = ("d01", "d02", "d03", "d05")`, add `_build_d01_pack(...)`, dynamic section 6 heading from `cad_revision` closing Wave 8A Minor #3)
- Modify: `src/dog_machines/bench_intake.py` (`BENCH_INTAKE_MACHINES = ("d01", "d02", "d03", "d05")`, add `"d01"` specs in `_protocol_metric_specs`)
- Create: `cad/printables/d01_printables.scad` (`4` single-body `Z = 0` desktop-FDM parts)
- Modify: `src/dog_machines/printable_stls.py` (add `D01_PRINTABLES_SCAD_REL`, `4` `D01` `PrintablePartSpec` entries, reposition `16` parts onto `4 × 4` platter at `Y = -315, -105, +105, +315 mm`, and change `d02_underbelt_glide_rail_clip` albedo to `(0.24, 0.68, 0.92, 1.0)` closing Minor #1 albedo overlap)
- Generate: `machines/d01/bench-prototype-pack.json`, `docs/D01_BENCH_PROTOTYPE.md`, `fabrication/d01/d01_cut_and_fastener_schedule.csv`, refreshed `docs/{D02,D03,D05}_BENCH_PROTOTYPE.md` (Rev C section 6 heading), `bench_logs/d01_ctp_template.json`, `docs/BENCH_MEASUREMENT_INTAKE.md`, `4` new `fabrication/printables/d01_*.stl` (`16` total), `machines/printable-stl-pack.json`, `docs/PRINTABLE_STL_PACK.md`, `godot/assets/models/printable_stls_kit.glb`, `renders/printable_stls_kit.png`
- Test: `tests/unit/test_bench_pack.py`, `tests/unit/test_bench_intake.py`, `tests/unit/test_printable_stls.py`, `tests/cad/test_printable_stls.py`

**Interfaces:**
- Consumes: `machines/d01/dxf-pack.json` from Task 1
- Produces:
  - `BENCH_PACK_MACHINES = ("d01", "d02", "d03", "d05")` (`TS-D01-01..06`, `FJ-D01-01..05`, `240 W` PSU / `183 W` peak, `45 CFM` / `0.308 m/s` face velocity / `0.142 s` EBCT, `45 kg` `2g` slat bending SF `2.15x` on `186.7 mm` span, `6202-2RS` bearing `L10h`, `3.24x` lateral tip SF)
  - `BENCH_INTAKE_MACHINES = ("d01", "d02", "d03", "d05")` and `bench_logs/d01_ctp_template.json`
  - `PRINTABLE_PART_SPECS` (`16` parts: `4` each for `d01`, `d02`, `d03`, `d05`), `machines/printable-stl-pack.json`, `godot/assets/models/printable_stls_kit.glb`

- [ ] **Step 1: Write failing unit & CAD tests for `D01` bench pack, intake, Minor #3, and `16`-part printable platter (Review Focus #5)**
  - Update `tests/unit/test_bench_pack.py` to assert `BENCH_PACK_MACHINES == ("d01", "d02", "d03", "d05")`, verify `D01` `TS-D01-01..06` all pass (`TS-D01-02` `0.000..0.036 mm`), `FJ-D01-01..05` exist, `slat_bending_screening` rejects `560 mm` and selects `186.7 mm` rails, and all 4 markdown docs render `## 6. Rev C CAD & DXF Redline Closures` (Minor #3).
  - Update `tests/unit/test_bench_intake.py` to assert `BENCH_INTAKE_MACHINES == ("d01", "d02", "d03", "d05")`, blank `d01_ctp_template.json` grades `INCOMPLETE`, filled passing `d01` record grades `PASS` with `physical_operation_authorized: false`, and threshold tamper fails closed.
  - Update `tests/unit/test_printable_stls.py` & `tests/cad/test_printable_stls.py` to assert `16` single-body `Z = 0` parts (`0` degenerate tris), `>= 20 mm` XY separation between every pair of bounding boxes on the `4 × 4` platter (`Review Focus #5`), distinct `D02` vs `D03` RGB colors (`d02_underbelt_glide_rail_clip` blue-dominant), and order-independent STL rebuild stability.

- [ ] **Step 2: Run tests to verify they fail**
  - Run: `PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py tests/unit/test_bench_intake.py tests/unit/test_printable_stls.py -v`
  - Expected: FAIL (`d01` missing from `BENCH_PACK_MACHINES`, `BENCH_INTAKE_MACHINES`, and `PRINTABLE_PART_SPECS`).

- [ ] **Step 3: Implement `_build_d01_pack`, `bench_intake` `d01`, `cad/printables/d01_printables.scad`, and `16`-part `printable_stls.py`**
  - Add `_build_d01_pack` and dynamic `cad_revision` section 6 heading in `src/dog_machines/bench_pack.py`.
  - Add `"d01"` protocol limits in `src/dog_machines/bench_intake.py`.
  - Create `cad/printables/d01_printables.scad` with `d01_45cfm_radial_impeller_168mm` (`168×168×30 mm`), `d01_tether_breakaway_clip_15n` (`84×46×26 mm`), `d01_slat_end_shroud_clip` (`108×44×30 mm`), and `d01_twist_bagger_funnel_collar` (`136×136×38 mm`, self-supporting 45° throat).
  - Update `src/dog_machines/printable_stls.py` for the `16`-part `4 × 4` platter (`Y = -315, -105, +105, +315 mm`) and `d02_underbelt_glide_rail_clip` albedo `(0.24, 0.68, 0.92, 1.0)`.
  - Run `--build` for `bench_pack`, `bench_intake`, and `printable_stls`.

- [ ] **Step 4: Run tests & validators to verify PASS**
  - Run: `PYTHONPATH=src python3 -m dog_machines.bench_pack --check && PYTHONPATH=src python3 -m dog_machines.bench_intake --check && PYTHONPATH=src python3 -m dog_machines.printable_stls --check && PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py tests/unit/test_bench_intake.py tests/unit/test_printable_stls.py tests/cad/test_printable_stls.py -v`
  - Expected: PASS (`4` bench packs, `4` blank intake templates, `16` single-body STLs, `0` degenerate tris, `>= 20 mm` platter gaps).

- [ ] **Step 5: Commit Task 2**
  - Commit `D01` bench pack, intake template, Minor #3 fix, and `16`-part printable STL kit.

---

### Task 3: `D01` `22`-Wire Build Manual (incl. Minor #4 SVG Text Check) & `14`-Scenario `1 ms` Safety HIL (`HIL-01`–`HIL-14` + Full Traces)

**Files:**
- Modify: `src/dog_machines/build_manual.py` (`BUILD_MANUAL_MACHINES = ("d01", "d02", "d03", "d05")`, add `_build_d01_manual`, `_D01_CTP_INSTRUMENTS`, `D01` harness SVG rendering & validator branches)
- Modify: `src/dog_machines/safety_hil.py` (add `D01PlantSim`, `HIL-12`–`HIL-14`, add downsampled `trace_samples` to `HIL-07` & `HIL-08` plus `fold_angle_deg` to `HIL-10` so all 14 scenarios drive live Godot waveforms, add `docs/manuals/d01_hil_timing_diagram.svg`, update `overall_simulation_verdict = "ALL_14_SIMULATED_PASS"`)
- Generate: `machines/d01/build-manual.json`, `docs/manuals/d01_harness_diagram.svg`, `docs/D01_BUILD_AND_WIRING_MANUAL.md`, `docs/D01_SHOP_CHECKLIST.md`, `machines/safety-hil-report.json`, `docs/manuals/d01_hil_timing_diagram.svg`, updated `docs/SAFETY_HIL_VERIFICATION.md`
- Test: `tests/unit/test_build_manual.py`, `tests/unit/test_safety_hil.py`

**Interfaces:**
- Consumes: `machines/d01/bench-prototype-pack.json`, `bench_logs/d01_ctp_template.json`, `machines/printable-stl-pack.json` from Task 2
- Produces:
  - `BUILD_MANUAL_MACHINES = ("d01", "d02", "d03", "d05")` (`machines/d01/build-manual.json` with `22` wires `W-D01-01..22`, `4` DIN strips `TB1`–`TB4`, `4` linkages `LK-D01-01..04`, `5` pre-power gates, `7` stages `STG-D01-01..07`)
  - `EXPECTED_HIL_SCENARIO_IDS = ("HIL-01", ..., "HIL-14")` with `overall_simulation_verdict == "ALL_14_SIMULATED_PASS"`, non-empty `trace_samples` on ALL `14` scenarios, and `fold_angle_deg` in `HIL-10` `trace_samples`

- [ ] **Step 1: Write failing unit tests for `D01` build manual (Review Focus #2), SVG `<text>` bbox overlap (Review Focus #3 / Minor #4), and `14`-scenario HIL**
  - Update `tests/unit/test_build_manual.py`:
    - Upgrade `_check_svg_no_box_overlap(svg_text)` to compute estimated `<text>` bounding boxes (`font-size`, `text-anchor`, `0.58 * fs * len(txt)` width, `1.0 * fs` height), failing if any `<text>` extends outside `viewBox` or overlaps another `<text>` (`Review Focus #3` / Minor #4).
    - Assert `BUILD_MANUAL_MACHINES == ("d01", "d02", "d03", "d05")`, `D01` has `22` wires, `4` DIN blocks, `4` linkages, `7` stages, distinct `TFUSE1` IN (`TB4:3`) vs OUT (`TB4:4`) terminals, dual-channel `PAW1` returning on `S12` & `S22`, and fail-closed tamper tests for `MCU1 -> KSAFE1`, `WASH_V` bypassing `TFUSE1`, and shared `TFUSE1` terminals (`Review Focus #2`).
  - Update `tests/unit/test_safety_hil.py`:
    - Assert `14` scenarios (`HIL-01`..`HIL-14`), `overall_simulation_verdict == "ALL_14_SIMULATED_PASS"`, `docs/manuals/d01_hil_timing_diagram.svg` parity, every scenario `HIL-01..HIL-14` has `len(trace_samples) >= 8`, `HIL-10` samples include `fold_angle_deg` reaching `>= 87.5`, `HIL-12` drops `<= 25 ms`, `HIL-13` snaps drum `<= 0.50 s`, `HIL-14` trips `TFUSE1 <= 40.0 °C`, and fail-closed tamper rejections on `HIL-12..14`.

- [ ] **Step 2: Run tests to verify they fail**
  - Run: `PYTHONPATH=src python3 -m unittest tests/unit/test_build_manual.py tests/unit/test_safety_hil.py -v`
  - Expected: FAIL (`d01` missing from `BUILD_MANUAL_MACHINES` and `EXPECTED_HIL_SCENARIO_IDS`, empty `HIL-07`/`HIL-08` traces).

- [ ] **Step 3: Implement `D01` build manual & `14`-scenario `safety_hil.py`**
  - Add `_D01_CTP_INSTRUMENTS`, `_build_d01_manual`, `D01` SVG harness layout (verifying zero `<text>` bbox overlaps), and validation rules in `src/dog_machines/build_manual.py`.
  - Add `D01PlantSim`, `_run_hil_12_d01_occ1_interlock`, `_run_hil_13_d01_ac_loss_spring_drum`, `_run_hil_14_d01_wash_heater_tfuse1`, `render_d01_hil_timing_svg`, compact `trace_samples` in `HIL-07` (`t_ms`, `pedal_n`, `drum_rot_deg`) & `HIL-08` (`t_s`, `drum_deg`, `eddy_temp_c`), and `fold_angle_deg` in `HIL-10` in `src/dog_machines/safety_hil.py`.
  - Run `--build` for `build_manual` and `safety_hil`.

- [ ] **Step 4: Run tests & validators to verify PASS**
  - Run: `PYTHONPATH=src python3 -m dog_machines.build_manual --check && PYTHONPATH=src python3 -m dog_machines.safety_hil --check && PYTHONPATH=src python3 -m unittest tests/unit/test_build_manual.py tests/unit/test_safety_hil.py -v`
  - Expected: PASS (`4` build manuals & SVGs with zero text/box overlap, `14/14` `ALL_14_SIMULATED_PASS`).

- [ ] **Step 5: Commit Task 3**
  - Commit `D01` build manual, checklists, SVGs, Minor #4 SVG check, and `14`-scenario Safety HIL.

---

### Task 4: Godot 4.7.2 Live Safety HIL Waveform Console (`Key H`), `D01` Build Guide, `16`-Part Print Kit & Wave 8A Godot Minors + Review & CI

**Files:**
- Modify: `src/dog_machines/home_fit.py` (add `D01` entries in `DXF_PLATE_TO_PART` & `BUILD_GUIDE_STAGE_PARTS`, add `_build_safety_hil_catalog(root)` embedding all `14` scenarios with `trace_channels`, `highlight_parts`, and `trace_samples` into `godot/data/catalog.json`)
- Create: `godot/scripts/hil_console_panel.gd` (`class_name HILConsolePanel extends Control` — native `_draw()` multi-channel waveform oscilloscope with limit lines, fault-onset marker, scrubbed playhead, hardware LED state header, and edge-clamping for `Review Focus #4`)
- Modify: `godot/scripts/machine_rig.gd` (add `set_hil_highlight_parts(parts: Array)`, `set_fold_angle_direct(frac: float)`, and `set_gate_angle_direct(angle_deg: float)` for live HIL 3D sync)
- Modify: `godot/scripts/printable_kit_viewer.gd` (scale `PART_ORDER` & `SHORT_LABELS` to `16` parts across `D01`/`D02`/`D03`/`D05`, add `D01` indigo label color, expand platter to `0.86 × 0.88 m`, raise `_cage_label` to `hy + 0.088` closing Minor #1)
- Modify: `godot/scripts/camera_rig.gd` (adjust `focus_printable_kit` distance slightly so the `16`-part `4 × 4` platter + elevated FDM cage label frame cleanly inside `1280 × 720`)
- Modify: `godot/scripts/hud_controller.gd` (add `HIL (H)` top-bar toggle, compact left-panel HIL Console selector/Play/Scrubber box, right-panel `HILConsolePanel` oscilloscope + scenario detail card, `D01 (7)` in Build Guide 2×2 switcher, Minor #2 fixes: lock `_explode_slider` when `deck_folded`, format `< 0.1 mm` tolerances to 3 decimals, interpolate `%d` Print Kit part count, tighten right-panel scrollbar margin)
- Modify: `godot/scripts/main.gd` (add `hil_console_mode`, `Key H` toggle, `Space` play/pause & `[ / ]` prev/next scenario in HIL mode, synchronized 3D machine switch, `HIL-10` live `0°..88°` fold & `HIL-08`/`HIL-13` rotary-drum playback, and lock `set_exploded()`/`Key E` while `deck_folded` is active closing Minor #2 & `Review Focus #1`)
- Modify: `godot/scripts/headless_verify.gd` & `godot/scripts/capture_views.gd` (add HIL Console, `D01` Build Guide, `16`-part Print Kit, `Review Focus #1` & `#4` assertions; render `12` `1280 × 720` PNGs adding `renders/godot_hil_console.png` & `renders/godot_d01_build_guide.png` and refreshing `renders/godot_printable_kit.png`)
- Modify: `tests/unit/test_schemas_and_home_fit.py`, `README.md`, and archive this plan at `docs/superpowers/plans/2026-12-23-wave9-d01-complete-tier-a-and-hil-console.md`

**Interfaces:**
- Consumes: `machines/d01/dxf-pack.json`, `machines/d01/build-manual.json`, `machines/printable-stl-pack.json`, `machines/safety-hil-report.json`
- Produces:
  - `godot/data/catalog.json` containing `"safety_hil"` (`14` scenarios with `trace_channels`, `highlight_parts`, `trace_samples`), `D01`/`D02`/`D03`/`D05` `build_guide` payloads, and `16`-part `printable_kit`
  - `HILConsolePanel.set_scenario(sc: Dictionary, progress: float)` & `MainSimulator.set_hil_console_mode(enabled: bool, scenario_idx: int = 0, snap_camera: bool = false)`
  - `12` verified `1280 × 720` Godot renders (`renders/godot_*.png`)

- [ ] **Step 1: Write failing catalog & Godot headless tests (covering `Review Focus #1` & `#4`)**
  - Update `tests/unit/test_schemas_and_home_fit.py` to assert `catalog["safety_hil"]["scenario_count"] == 14`, all `14` scenarios carry non-empty `trace_channels` & `trace_samples`, `d01` has a `7`-stage `build_guide` and `6` DXF mappings, and `printable_kit["part_count"] == 16`.
  - Add assertions to `godot/scripts/headless_verify.gd` verifying:
    - `16`-part `PrintableKitViewer` loads all `16` parts (`D01`+`D02`+`D03`+`D05`),
    - `D01` Build Guide (`7` stages) highlights active/completed/ghosted subassemblies,
    - `HILConsolePanel` renders all `14` scenarios, clamps out-of-range progress (`-0.5`, `1.5`), switches cleanly between `ms` and `s` axes, and handles `0`/`1`-sample traces without error (`Review Focus #4`),
    - `MainSimulator` `HIL-10` playback smoothly folds `D03` to `+88°` (`_fold_amount >= 0.99`) and resets to `0°` on exit, AND `set_exploded(0.5)` is blocked/clamped to `0.0` while `deck_folded == true` (`Review Focus #1` & Minor #2).

- [ ] **Step 2: Run catalog & Godot headless tests to verify they fail**
  - Run: `PYTHONPATH=src python3 -m unittest tests/unit/test_schemas_and_home_fit.py -v && godot --headless --path godot --script res://scripts/headless_verify.gd`
  - Expected: FAIL (`safety_hil` missing from `catalog.json`, `hil_console_panel.gd` missing, `PrintableKitViewer` still `12` parts).

- [ ] **Step 3: Implement `home_fit.py`, `hil_console_panel.gd`, `machine_rig.gd`, `printable_kit_viewer.gd`, `camera_rig.gd`, `hud_controller.gd`, `main.gd`, `capture_views.gd` & `README.md`**
  - Update `src/dog_machines/home_fit.py` and regenerate `godot/data/catalog.json` (`python3 -m dog_machines.home_fit`).
  - Create `godot/scripts/hil_console_panel.gd` and wire HIL Console mode (`Key H`), `D01 (7)` Build Guide, `16`-part `4 × 4` Print Kit, and all Minor #1/#2 fixes across `machine_rig.gd`, `printable_kit_viewer.gd`, `camera_rig.gd`, `hud_controller.gd`, and `main.gd`.
  - Update `godot/scripts/capture_views.gd` to render `12` views (including `godot_hil_console.png` showing `HIL-10` mid-fold with live oscilloscope + `D03` tilted deck, `godot_d01_build_guide.png`, and refreshed `16`-part `godot_printable_kit.png`), inspect renders visually via `read_file`, update `README.md`, and archive the plan to `docs/superpowers/plans/2026-12-23-wave9-d01-complete-tier-a-and-hil-console.md`.

- [ ] **Step 4: Run full verification suite (all unit tests, CAD tests, 12 `--check` validators, clean-cache Godot headless verify & visual render inspection)**
  - Run all checks in a single chained verification command (exact commands in Verification Plan below) and visually inspect the new/updated PNG renders with `read_file`.
  - Expected: 100% PASS, zero Godot errors, zero visual overlap/clipping.

- [ ] **Step 5: Commit, run ONE fresh-context `pro` whole-branch review, execute ONE RED→GREEN fix pass (if needed), push to `origin/main`, confirm green GitHub Actions CI, and update `walkthrough.md`**
  - Launch one fresh `research` subagent (`Model: "pro"`) auditing the entire Wave 9A diff against Global Constraints & Review Focus.
  - Fix every Critical/Important finding (writing failing tests first -> RED -> GREEN), re-verify the full suite, push to `origin/main`, watch `gh run watch` until all 3 CI jobs pass, and update `walkthrough.md` with rulings, verified renders, and any deferred minors.

---

## Verification Plan

Every single check below will be executed fresh before claiming completion:

```bash
cd /workspace/dog-walk-potty-machines && \
PYTHONPATH=src python3 -m dog_machines.ledger --check && \
PYTHONPATH=src python3 -m dog_machines.home_fit --check && \
PYTHONPATH=src python3 -m dog_machines.sub_bom --check && \
PYTHONPATH=src python3 -m dog_machines.safety_wiring --check && \
PYTHONPATH=src python3 -m dog_machines.dxf_packs --check && \
PYTHONPATH=src python3 -m dog_machines.bench_pack --check && \
PYTHONPATH=src python3 -m dog_machines.test_rig --check && \
PYTHONPATH=src python3 -m dog_machines.printable_stls --check && \
PYTHONPATH=src python3 -m dog_machines.bench_intake --check && \
PYTHONPATH=src python3 -m dog_machines.build_manual --check && \
PYTHONPATH=src python3 -m dog_machines.safety_hil --check && \
PYTHONPATH=src python3 -m dog_machines.sheet_nesting --check && \
PYTHONPATH=src python3 -m unittest discover -s tests/unit -v && \
PYTHONPATH=src python3 -m unittest discover -s tests/cad -v && \
rm -rf godot/.godot && \
godot --headless --path godot --script res://scripts/headless_verify.gd && \
xvfb-run -a godot --path godot --rendering-driver opengl3 --script res://scripts/capture_views.gd
```

Plus visual inspection of `renders/d01.png`, `renders/printable_stls_kit.png`, `renders/godot_printable_kit.png`, `renders/godot_d01_build_guide.png`, and `renders/godot_hil_console.png`, followed by remote GitHub Actions CI confirmation (`gh run list` / `gh run watch`).
