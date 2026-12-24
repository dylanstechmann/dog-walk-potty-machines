# Wave 10A: Complete 5/5 Residential Lineup (`D04` Acoustic/HEPA Carbon-Pod Booth), `17/17` Safety HIL & Wave 9A Minor Closures Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (native inline execution) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the full fabrication, analytical, wiring, `1 ms` HIL, and interactive Godot digital thread for all **5/5 residential home concepts** by closing `D04` Enclosed Carbon-Pod Walk & Relief Booth (`Tier B Conditional Home`: `Rev C` CAD with under-slat glide rails & aligned drawer, `6` CNC/laser DXFs -> `30` tracked DXFs, stock sheet nesting, acoustic/HEPA/stack-vent bench pack, blank `CTP-01`–`CTP-06` intake, `4` desktop-FDM printables -> `20`-part `4 × 5` platter, `22`-wire build manual, and `3` new `1 ms` HIL scenarios -> `17/17` `ALL_17_SIMULATED_PASS` with live Godot `LOUV1` fail-open rooftop damper animation), while closing all `9` Wave 9A deferred minors plus the pre-existing `D02` SVG `TAG-TB23` label.

**Architecture:** All `D04` CAD, fabrication, analytical, wiring, and `1 ms` HIL artifacts extend the existing zero-dependency `src/dog_machines/` fail-closed pipeline with zero new third-party dependencies or CI jobs, preserving `D04`'s honest **`Tier B Conditional Home`** classification (`92.0 kg > 80 kg`, `1.15 kg > 0.75 kg` overhead fail-open louver/impeller). `home_fit.py` embeds all `17` HIL scenarios, all `5/5` residential Build Guides (`D01`–`D05`), and the `20`-part `4 × 5` FDM platter into `godot/data/catalog.json`, consumed by Godot 4.7.2 (`machine_rig.gd` procedural rooftop `LOUV1` fail-open damper, `hil_console_panel.gd` dark limit-label pills, and `printable_kit_viewer.gd` `225 mm`-pitch `4 × 5` platter).

**Tech Stack:** OpenSCAD (3D + 2D DXF + binary STL), stock Python 3 (`unittest`, `src/dog_machines/*`, zero third-party deps), Godot 4.7.2 (GDScript, `GLTFDocument`, native `_draw()` charts), GitHub Actions CI.

**Spec / Context:** Builds directly on verified `origin/main` (`5e89c8f`, Wave 9A complete, GitHub Actions CI run `51451183726` 3/3 PASS) and the existing `D04` baseline ledgers (`machines/d04/profile.json`, `machines/d04/sub-bom.json`, `machines/d04/safety-wiring.json`, `cad/machines/d04_carbon_pod_booth.scad`).

---

## Global Constraints

- **Personal hobby framing (`AGENTS.md`):** Keep AI-assisted development visible in public overviews; credit open-source software/methods honestly; zero employment pitches, resume bullets, or solo-authorship claims.
- **Zero third-party Python dependencies:** All `src/dog_machines/` modules and `tests/` run on stock Python 3 stdlib only.
- **Strict honest status boundary:** Every JSON/Markdown/SVG artifact must preserve `simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`, zero currency strings (`validate_no_currency`), and zero host paths (`validate_no_host_paths`).
- **Deterministic parity across all `12` CI validators:** All `12` `--check` CLIs in `.github/workflows/cad-and-godot-ci.yml`, all Python unit tests, all OpenSCAD CAD tests, and clean-cache Godot 4.7.2 `headless_verify.gd` must pass on fresh checkouts with zero spurious binary STL diffs.
- **Honest Tier B preservation:** `D04` must remain `Tier B` (`92.0 kg`, `1.15 kg` overhead moving mass, `0.00 kg` Sub-BOM mass delta); never artificially downgrade its mass or overhead assembly to game `Tier A`.

## Review Focus

1. **`D04` `440 × 760 mm` splash-liner orientation, `Z = 32..116 mm` drawer bay parity, `44`-slat loop nesting & Rev C glide-rail clearances:** `d04_interior_splash_liner.dxf` must be `440 mm` wide × `760 mm` tall (bottom slots on `440 mm` edge, never transposed), `d04_base_plinth_side_plate.dxf` (`310 × 84 mm` bay at `Y = -48` -> `Z = 32..116`) must align with 3D `d04_waste_drawer()` (`80 mm`, `Z = 34..114`), `44` continuous-loop birch slats must nest onto one `1525 × 1525 mm` sheet, and Rev C under-slat rails/tie-bars must clear `d04_belt()` shrouds (`|Y| = 293..307`) and return slats (`Z <= 143.6`).
2. **`D04` acoustic attenuation (`46 dBA`), HEPA H13 + `2.5 kg` carbon static pressure, `Ø68 mm` roller parity & honest `Tier B` preservation:** `bench_pack.py` must reject an unlined aluminum shell (`> 58 dBA`) and an undersized axial fan across HEPA H13, compute `80 CFM` radial static-pressure margin + carbon EBCT + `Ø68 mm` drum parity (`roller_r = 34`), and preserve `Tier B` flags untouched.
3. **`D04` `LOUV1` fail-open rooftop damper + stack-ventilation physics (`HIL-16`), `TFUSE1`/`MCU1` STO isolation & `0.58`-factor SVG bbox checks across all `5` manuals:** `D04PlantSim` (`HIL-15`–`HIL-17`) must hold `deck_mps == 1.60 m/s` prior to AC loss at `t = 20 ms`, open `LOUV1` `10° -> 85°` in `<= 0.40 s`, keep passive stack `ΔCO₂ < 250 ppm` & `ΔT < 2.5 °C`, enforce disjoint `TB4:3`/`TB4:4` `TFUSE1` + dual-channel `OCC1 -> PORT1 -> KSAFE1` + zero `MCU1` contact with `KSAFE1`/`TB3`, and pass full `<text>` bbox overlap checks at `0.58 × font-size` across all `5` SVGs (`D01`–`D05`) including corrected `TAG-TB23` on `D02`.
4. **Godot `17`-scenario HIL Console (`HIL-16` live `D04` rooftop `LOUV1` damper animation, dark limit-label pills, zero playback churn & `KEY_X` Print-Kit lock):** Scrubbing `HIL-16` (`0% -> 100%`) must animate `D04`'s rooftop `LOUV1` damper blades (`10° -> 85°`), exiting HIL Console must reset `LOUV1` and restore pre-HIL `active_machine_id`, `KEY_X` must not toggle cutaway while in Print Kit mode, and `5/5` Residential Build Guides (`D01`–`D05`) must step cleanly.
5. **`20`-part `4 × 5` FDM platter spacing (`>= 20 mm`), single-body topology, zero degenerate triangles & support-free overhang compliance:** All `20` STLs (`D01`–`D05`) must fit `<= 250 × 210 × 210 mm`, sit at `Z_min == 0.0`, have `1` connected component, `0` degenerate triangles, `< 30 mm²` flat mid-air overhang on all support-free parts, and `>= 20 mm` pairwise XY separation across all `190` pairs on the `225 mm`-pitch `4 × 5` platter (`printable_stls_kit.glb`).

---

## Verification Plan

```bash
# 1. All 12 fail-closed parity & schema ledgers
for m in ledger home_fit sub_bom safety_wiring dxf_packs bench_pack test_rig printable_stls bench_intake build_manual sheet_nesting safety_hil; do
  PYTHONPATH=src python3 -m dog_machines.$m --check || exit 1
done

# 2. All stock-Python unit tests & OpenSCAD CAD tests
PYTHONPATH=src python3 -m unittest discover -s tests/unit -v
PYTHONPATH=src python3 -m unittest discover -s tests/cad -v

# 3. Clean-cache Godot 4.7.2 headless verification & 14-view OpenGL 3 screenshot capture
rm -rf godot/.godot
godot --headless --audio-driver Dummy --path godot --script res://scripts/headless_verify.gd
xvfb-run -a godot --path godot --rendering-driver opengl3 --script res://scripts/capture_views.gd
```
