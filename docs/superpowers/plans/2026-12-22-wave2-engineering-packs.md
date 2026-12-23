# Wave 2 — Engineering Packs (`D02`/`D05` DXFs, Sub-BOMs, Hardware Safety Schematics) & Deferred Minors Polish Plan

> **For agentic workers:** Once approved, execute task-by-task using `superpowers:executing-plans` (Native) or `superpowers:subagent-driven-development` (Subagent-driven). Steps use checkbox (`- [ ]`) syntax for tracking.

## Goal Description

Deepen [dog-walk-potty-machines](README.md) with a Wave 2 engineering release modeled after the hardware-rigor progression of `diaper-changing-machines`, while cleaning up all 6 deferred review minors from Wave 1:

1. **Resolve all 6 deferred Wave 1 review minors** across Python validators, OpenSCAD GUI guardrails, Godot 4.7.2 (`D05` passive power-loss immunity, per-machine GLB explode offsets, `.pck`-safe `append_from_buffer`, raised Showroom plaques), and GitHub Actions CI (SHA-256 pinned Godot binary).
2. **Reconciled Hardware Sub-BOMs (`D01`–`D06`):** Zero-dependency `sub_bom.py` generating and checking `machines/d01..d06/sub-bom.json` with exact mass parity (`±0.2 kg`) against each machine's `profile.json`, separating CAD-modeled assemblies (`fabricated_structural`, `printable_petg_pom`, `cots_hardware_and_drive`, `soft_contact_and_consumables`) from explicitly marked `cad_modeled: false` COTS fasteners, bearings, and seals.
3. **Zero-Software Hardware Safety Netlists, Single-Fault FMEAs & Vector SVG Schematics (`D01`–`D06`):** Zero-dependency `safety_wiring.py` generating `machines/d01..d06/safety-wiring.json`, crisp XML-validated vector SVG schematics (`docs/schematics/d01..d06_safety_schematic.svg`), Canine Test Protocol traceability (`CTP-01`–`CTP-06`, all `hardware_status: "unmeasured"`), and `docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md`. Contrasts `D02`'s dual-channel 24 V DC Hardware-STO occupancy cutoff & 40 °C mechanical wash fuse with `D05`'s `0 W` weight-actuated mechanical pedal latch.
4. **Parametric OpenSCAD 2D CNC/Laser DXF Fabrication Packs (`D02` Home Flagship & `D05` Zero-Electronics Champion):** 12 parametric 2D plates (`cad/dxf/d02_plates.scad` & `cad/dxf/d05_plates.scad`) compiled natively by `openscad -o`, parsed & verified in pure Python (`dxf_packs.py`) for closed contour/bounds parity (`machines/{d02,d05}/dxf-pack.json`), rendered to 2D SVG cut-sheet previews (`docs/dxf_previews/{d02,d05}_plates_sheet.svg`), and documented in `docs/D02_D05_ENGINEERING_PACKS.md`.

> [!NOTE]
> **Honest Status Boundary:** All sub-BOMs, hardware safety schematics, FMEA netlists, and 2D CNC/laser DXF profiles remain **AI-assisted hobby concept studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). Zero currency or pricing strings appear anywhere in tracked artifacts.

---

## User Review Required

> [!IMPORTANT]
> **Please confirm before execution starts:**
> 1. **Branch & Push Strategy:** Work on a feature branch `wave/wave2-engineering-packs` and push + open a PR (or push straight to `main` after local verification)? Plan defaults to pushing directly to `main` (matching Wave 1 solo hobby workflow) unless you prefer a PR first.
> **Archive Note:** Executed and merged to `main` in Wave 2 (`8765150`..`304e840`); retained as historical planning record.
> 2. **Tracked DXF & SVG Artifacts:** Plan commits the 12 generated `.dxf` plates (`fabrication/{d02,d05}/*.dxf`, ~192 KiB total), 6 vector safety schematics (`docs/schematics/*.svg`), and 2 DXF cut-sheet preview SVGs (`docs/dxf_previews/*.svg`) so everything renders directly on GitHub without running OpenSCAD first, gated by `--check` parity in CI.
> 3. **Execution Approach:** **Native** in this session + fresh whole-branch reviewer at the end (recommended — the Python schemas, OpenSCAD 2D/3D contracts, Godot `catalog.json`, and CI checks are tightly interconnected across 5 tasks) vs. **Subagent-driven**.

## Open Questions

- Should Wave 2 commits push directly to `main` (triggering CI on `main`) or open a pull request from `wave/wave2-engineering-packs` first?
- Confirm **Native** vs. **Subagent-driven** execution.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph SCAD["OpenSCAD CAD (cad/)"]
        M3D["machines/d01..d06_*.scad (+ else assert)"]
        M2D["dxf/d02_plates.scad & d05_plates.scad (12 2D plates)"]
    end

    subgraph PY["Zero-Dep Python 3.12 Validators & Generators (src/dog_machines/)"]
        CORE["ledger.py, dog_envelopes.py, stl_to_glb.py, home_fit.py"]
        BOM["sub_bom.py (D01-D06 reconciled BOMs)"]
        SAFE["safety_wiring.py (D01-D06 FMEA + SVG schematics)"]
        DXF["dxf_packs.py (DXF compile, contour parser & cut-sheet SVG)"]
        CORE --> BOM
        CORE --> SAFE
        M2D --> DXF
    end

    subgraph ART["Tracked Engineering Artifacts"]
        JSON["machines/d01..d06/{sub-bom,safety-wiring}.json + dxf-pack.json"]
        SVG["docs/schematics/*.svg + docs/dxf_previews/*.svg"]
        DXFF["fabrication/{d02,d05}/*.dxf (12 CNC/laser plates)"]
        DOCS["docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md & D02_D05_ENGINEERING_PACKS.md"]
    end

    subgraph GODOT["Godot 4.7.2 Simulator (godot/)"]
        G["catalog_loader.gd (append_from_buffer), cycle_controller.gd (D05 0W), machine_rig.gd (per-machine explode)"]
    end

    BOM --> JSON
    SAFE --> JSON
    SAFE --> SVG
    SAFE --> DOCS
    DXF --> DXFF
    DXF --> SVG
    DXF --> DOCS
    CORE --> G
    M3D --> CORE
```

---

## Global Constraints

- **Zero third-party Python dependencies:** All new modules (`sub_bom.py`, `safety_wiring.py`, `dxf_packs.py`) and tests use strictly stock Python `3.12` stdlib (`json`, `math`, `re`, `xml.etree.ElementTree`, `subprocess`, `tempfile`, `unittest`).
- **Honest status & hygiene gates:** Every new JSON, SVG, DXF manifest, and Markdown doc passes `validate_status_boundary`, `validate_no_host_paths` (including fixed Windows `<drive>:\Users\` regex), and `validate_no_currency`. Every physical test & protective function carries `hardware_status: "unmeasured"` and `bench_measurements: []`.
- **Non-mutating tests:** `tests/cad/` DXF compilation tests write into `tempfile.TemporaryDirectory()` via `output_dir` so running `unittest` never dirties tracked files.
- **Exact parity in CI:** `sub_bom --check`, `safety_wiring --check`, `dxf_packs --check`, `ledger --check`, `home_fit --check`, unit tests, OpenSCAD 3D + 2D DXF tests, and clean-cache Godot 4.7.2 headless verification all pass green in `.github/workflows/cad-and-godot-ci.yml`.

## Review Focus

1. **DXF parser & non-empty geometry verification:** OpenSCAD 2D DXF exports must produce valid `ENTITIES` with non-zero bounding extents matching each plate's nominal `(width_mm, height_mm)` within `±1.5 mm`, and an unknown `-D plate=` must fail closed via `assert(false)` (*pinned in Task 4*).
2. **Sub-BOM mass reconciliation & `cad_modeled: false` isolation:** Sum of CAD-modeled group masses must match `profile.json` `estimated_mass_kg` within `±0.20 kg`, and unmodeled COTS fasteners/seals must carry `cad_modeled: false` and never double-count into CAD solid counts (*pinned in Task 2*).
3. **Zero-software safety isolation invariant:** Every automated machine (`D01`–`D04`, `D06`) must have at least one `hardware_cutoff` component on its actuator power domain independent of `logic_non_safety` MCU control, every net endpoint must resolve to a declared component ID, and every SVG must parse cleanly via `xml.etree.ElementTree.fromstring` (*pinned in Task 3*).
4. **`D05` `0 W` passive immunity & per-machine explode direction in Godot:** Toggling `power_loss` on `D05` (`electronics_required: false`) must NOT halt `WALK` or enter `FAULT_STOP`, and exploding `D03` must move `odor_fan` `+X` outward away from the wall cabinet (*pinned in Task 1*).
5. **`.pck`-safe Godot GLB loading & CI Godot binary SHA-256 verification:** `CatalogLoader.load_glb_scene` using `append_from_buffer(FileAccess.get_file_as_bytes(res_path), "", state)` must still load all 6 `.glb` models on a clean cache (`rm -rf godot/.godot`), and CI must verify the exact SHA-256 (`8d106cbe6144c2dc7e881d61d2429c1a8a76e6b22ef48bd5e48dcf934953f71e`) of the downloaded Godot binary (*pinned in Task 1 & Task 5*).

---

## Proposed Changes

### Task 1: Resolve All 6 Deferred Wave 1 Review Minors

**Files:**
- `[MODIFY]` [__init__.py](src/dog_machines/__init__.py)
- `[MODIFY]` [ledger.py](src/dog_machines/ledger.py)
- `[MODIFY]` [dog_envelopes.py](src/dog_machines/dog_envelopes.py)
- `[MODIFY]` [stl_to_glb.py](src/dog_machines/stl_to_glb.py)
- `[MODIFY]` [scad_pipeline.py](src/dog_machines/scad_pipeline.py)
- `[MODIFY]` [home_fit.py](src/dog_machines/home_fit.py)
- `[MODIFY]` [d01_rear_dock_mill.scad](cad/machines/d01_rear_dock_mill.scad) .. [d06_commercial_tunnel.scad](cad/machines/d06_commercial_tunnel.scad)
- `[MODIFY]` [catalog_loader.gd](godot/scripts/catalog_loader.gd)
- `[MODIFY]` [cycle_controller.gd](godot/scripts/cycle_controller.gd)
- `[MODIFY]` [machine_rig.gd](godot/scripts/machine_rig.gd)
- `[MODIFY]` [headless_verify.gd](godot/scripts/headless_verify.gd)
- `[MODIFY]` [test_schemas_and_home_fit.py](tests/unit/test_schemas_and_home_fit.py)
- `[MODIFY]` [test_stl_to_glb.py](tests/unit/test_stl_to_glb.py)

**Interfaces:**
- Produces:
  - `home_fit.build_godot_catalog` embeds per-machine `explode_offsets_m: dict[str, list[float]]` (with `D03.odor_fan = [0.16, 0.12, 0.0]` outward `+X`).
  - `ledger.FORBIDDEN_HOST_PATH_RE` catches single-backslash `<drive>:\Users\...`; `_validate_footprint` rejects Python `bool`; `dog_envelopes.load_dog_envelopes` uses `loads_strict_json`.
  - `stl_to_glb.scad_mm_to_godot_m` eliminates `-0.0` via `+ 0.0`.
  - All 6 `.scad` files end with `else { assert(false, str("Unknown part: ", part)); }`.
  - `CatalogLoader.load_glb_scene` uses `GLTFDocument.append_from_buffer(FileAccess.get_file_as_bytes(res_path), "", state)`.
  - `CycleController` keeps `D05` (`electronics_required == false`) running cleanly under `power_loss` with passive charcoal decay (`fan_purge_rate_ppm_s`).
  - `MachineRig` reads per-machine `explode_offsets_m` from `machine_data` and raises Showroom `_tier_plaque` by `+0.16 m` (`top_y + 0.40 m`).

- [ ] **Step 1 (RED):** Add failing unit tests in `test_schemas_and_home_fit.py` (Windows `<drive>:\Users\alice` rejected, `bool` in footprint rejected, `NaN` in `dog_envelopes` rejected, `explode_offsets_m` present in Godot catalog), `test_stl_to_glb.py` (`scad_mm_to_godot_m((0,0,0))` has zero `-0.0` sign bits), and `headless_verify.gd` (`D05` ignores `power_loss` halt; `D03` exploded `odor_fan` shifts `+X > 0`).
- [ ] **Step 2:** Run Python unit + Godot headless tests and verify RED failures.
- [ ] **Step 3 (GREEN):** Implement all 6 minor fixes across Python, OpenSCAD, and Godot, regenerate `godot/data/catalog.json`, and re-export affected GLBs if needed.
- [ ] **Step 4:** Re-run unit tests, `ledger --check`, `home_fit --check`, and clean-cache Godot `headless_verify.gd` to confirm PASS.
- [ ] **Step 5:** Commit (`fix: resolve all 6 Wave 1 deferred review minors across Python, OpenSCAD, and Godot`).

---

### Task 2: Reconciled Hardware Sub-BOMs (`D01`–`D06`)

**Files:**
- `[NEW]` `src/dog_machines/sub_bom.py`
- `[NEW]` `machines/d01..d06/sub-bom.json` *(generated)*
- `[NEW]` `tests/unit/test_sub_bom.py`

**Interfaces:**
- Consumes: `EXPECTED_MACHINE_IDS`, `validate_all_profiles`, `loads_strict_json`, `validate_no_host_paths`, `validate_no_currency`, `write_json_clean` from `ledger.py`; `REQUIRED_STATUS_BOUNDARY`, `validate_status_boundary` from `schemas.py`.
- Produces:
  - `SUB_BOM_SCHEMA = "dog-walk-potty-machines/machine-sub-bom/1"`
  - `SUB_BOM_CATEGORIES = ("fabricated_structural", "printable_petg_pom", "cots_hardware_and_drive", "soft_contact_and_consumables")`
  - `build_sub_bom(machine_id: str, profile: dict) -> dict`
  - `validate_sub_bom(payload: dict, expected_machine_id: str, profile: dict) -> dict` (checks schema, status boundary, no host paths/currency, exact category totals, reconciled mass within `±0.20 kg` of `profile["dimensions"]["estimated_mass_kg"]`, `cad_modeled == False` on every `cots_fastener_schedule` item, non-empty `assembly_sequence` and `serviceability_notes`)
  - CLI: `PYTHONPATH=src python3 -m dog_machines.sub_bom [--check]`

- [ ] **Step 1 (RED):** Write `tests/unit/test_sub_bom.py` testing all 6 machines' sub-BOM generation, mass parity against `profile.json`, rejection of `cad_modeled: true` inside `cots_fastener_schedule`, rejection of currency strings, and `--check` parity validation.
- [ ] **Step 2:** Run `PYTHONPATH=src python3 -m unittest tests/unit/test_sub_bom.py -v` and confirm failure (`ModuleNotFoundError`).
- [ ] **Step 3 (GREEN):** Implement `src/dog_machines/sub_bom.py` with realistic mechanical subsystem breakdowns for all 6 dog concepts (`D01`–`D06`), generate `machines/d01..d06/sub-bom.json`, and update `src/dog_machines/__init__.py`.
- [ ] **Step 4:** Run `PYTHONPATH=src python3 -m dog_machines.sub_bom --check` and full `tests/unit` suite to confirm PASS.
- [ ] **Step 5:** Commit (`feat(bom): add reconciled hardware sub-BOMs and fastener schedules for D01-D06`).

---

### Task 3: Zero-Software Hardware Safety Netlists, Single-Fault FMEAs & Vector SVG Schematics (`D01`–`D06`)

**Files:**
- `[NEW]` `src/dog_machines/safety_wiring.py`
- `[NEW]` `machines/d01..d06/safety-wiring.json` *(generated)*
- `[NEW]` `docs/schematics/d01..d06_safety_schematic.svg` *(generated)*
- `[NEW]` `docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md` *(generated)*
- `[NEW]` `tests/unit/test_safety_wiring.py`

**Interfaces:**
- Consumes: `validate_all_profiles` (`ledger.py`), `validate_all_sub_boms` (`sub_bom.py`), `validate_status_boundary` (`schemas.py`).
- Produces:
  - `SAFETY_WIRING_SCHEMA = "dog-walk-potty-machines/safety-wiring-netlist/1"`
  - `VALID_SAFETY_ROLES = ("power_source", "hardware_cutoff", "passive_mechanical", "actuator", "logic_non_safety", "test_point")`
  - `build_safety_wiring(machine_id: str, profile: dict) -> dict` covering power/energy domains, components, nets, single-fault FMEA rows (`>= 5` scenarios per machine: occupancy-during-wash, paw/tail pinch, power loss, wash-heater overtemp/stuck-valve, carbon fan stall), and Canine Test Protocol (`CTP-01`–`CTP-06`, all `hardware_status: "unmeasured"`, `bench_measurements: []`).
  - `render_safety_schematic_svg(netlist: dict) -> str`: pure-Python crisp dark-header engineering SVG diagram showing isolated safety domains, color-coded hardware-cutoff vs. passive-mechanical vs. non-safety logic blocks, directed signal/power nets, and `SIMULATION ONLY — HARDWARE UNMEASURED` footer.
  - `validate_safety_wiring(payload: dict, expected_id: str, profile: dict) -> dict` (verifies zero-software hardware cutoff independence on powered machines, passive mechanical interlock on `D05`, referential integrity of all net endpoints & FMEA component refs, `hardware_status == "unmeasured"`, and XML well-formedness of rendered SVG).
  - CLI: `PYTHONPATH=src python3 -m dog_machines.safety_wiring [--check]`

- [ ] **Step 1 (RED):** Write `tests/unit/test_safety_wiring.py` asserting all 6 netlists pass schema + FMEA + net-endpoint integrity, automated machines (`D01`–`D04`, `D06`) enforce hardware cutoff independent of MCU logic, `D05` enforces `0 W` passive mechanical interlocks, every SVG parses cleanly with `ET.fromstring`, and tampering with `hardware_status: "measured"` or dangling net IDs raises `SchemaValidationError`.
- [ ] **Step 2:** Run `PYTHONPATH=src python3 -m unittest tests/unit/test_safety_wiring.py -v` and confirm failure.
- [ ] **Step 3 (GREEN):** Implement `src/dog_machines/safety_wiring.py`, generate all 6 `safety-wiring.json`, all 6 `docs/schematics/d01..d06_safety_schematic.svg`, and `docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md`.
- [ ] **Step 4:** Visually inspect `docs/schematics/d02_safety_schematic.svg` and `docs/schematics/d05_safety_schematic.svg` (or render/inspect XML layout cleanly) and run `PYTHONPATH=src python3 -m dog_machines.safety_wiring --check` + `tests/unit` to confirm PASS.
- [ ] **Step 5:** Commit (`feat(safety): add zero-software safety netlists, single-fault FMEAs, and SVG schematics for D01-D06`).

---

### Task 4: OpenSCAD 2D CNC/Laser DXF Fabrication Packs for `D02` & `D05`

**Files:**
- `[NEW]` `cad/dxf/d02_plates.scad`
- `[NEW]` `cad/dxf/d05_plates.scad`
- `[NEW]` `src/dog_machines/dxf_packs.py`
- `[NEW]` `fabrication/d02/*.dxf` *(6 compiled plates)*
- `[NEW]` `fabrication/d05/*.dxf` *(6 compiled plates)*
- `[NEW]` `machines/d02/dxf-pack.json` *(generated manifest)*
- `[NEW]` `machines/d05/dxf-pack.json` *(generated manifest)*
- `[NEW]` `docs/dxf_previews/d02_plates_sheet.svg` *(generated 6-plate sheet)*
- `[NEW]` `docs/dxf_previews/d05_plates_sheet.svg` *(generated 6-plate sheet)*
- `[NEW]` `docs/D02_D05_ENGINEERING_PACKS.md` *(generated dossier)*
- `[NEW]` `tests/cad/test_dxf_packs.py`

**Interfaces:**
- Consumes: `validate_all_profiles` (`ledger.py`), `validate_all_sub_boms` (`sub_bom.py`), `validate_all_safety_wiring` (`safety_wiring.py`).
- Produces:
  - `DXF_PACK_SCHEMA = "dog-walk-potty-machines/dxf-fabrication-pack/1"`
  - `DXF_PACK_MACHINES = ("d02", "d05")`
  - `parse_dxf_geometry(path: Path) -> DxfGeometryStats` (pure-Python parser extracting `LINE` / `ARC` / `CIRCLE` / `LWPOLYLINE` entities, segment count, and exact 2D bounding box `(min_x, min_y, max_x, max_y)` in mm; fails closed on 0 entities!)
  - `compile_dxf_pack(machine_id: str, repo_root: Path | None = None, output_dir: Path | None = None) -> dict` (compiles all 6 plates via `openscad -D plate="<id>" -o <out.dxf>`, asserts nominal bounding width/height parity within `±1.5 mm`, renders a 2×3 multi-plate SVG cut sheet, writes `dxf-pack.json` when `output_dir is None`)
  - CLI: `PYTHONPATH=src python3 -m dog_machines.dxf_packs [--build | --check]`

- [ ] **Step 1 (RED):** Write `tests/cad/test_dxf_packs.py` asserting:
  - Non-mutating `compile_dxf_pack("d02", output_dir=tmp)` and `compile_dxf_pack("d05", output_dir=tmp)` produce all 6 DXF files per machine with `entity_count >= 8` and nominal bounding box parity `±1.5 mm`.
  - Unknown `-D plate="invalid_plate"` fails closed with non-zero OpenSCAD exit (`assert(false)`).
  - Tracked `fabrication/{d02,d05}/*.dxf`, `machines/{d02,d05}/dxf-pack.json`, `docs/dxf_previews/*.svg`, and `docs/D02_D05_ENGINEERING_PACKS.md` pass `dxf_packs --check`.
- [ ] **Step 2:** Run `PYTHONPATH=src python3 -m unittest tests/cad/test_dxf_packs.py -v` and confirm failure.
- [ ] **Step 3 (GREEN):** Implement `cad/dxf/d02_plates.scad`, `cad/dxf/d05_plates.scad`, and `src/dog_machines/dxf_packs.py`; run `PYTHONPATH=src python3 -m dog_machines.dxf_packs --build` to emit all 12 `.dxf` plates, both `dxf-pack.json` manifests, both SVG cut sheets, and `docs/D02_D05_ENGINEERING_PACKS.md`.
- [ ] **Step 4:** Verify `dxf_packs --check` and `tests/cad/test_dxf_packs.py` PASS cleanly without modifying tracked files.
- [ ] **Step 5:** Commit (`feat(dxf): add parametric OpenSCAD 2D CNC/laser DXF fabrication packs for D02 and D05`).

---

### Task 5: Docs, CI Hardening (Godot SHA-256 + Wave 2 Checks), Final Review & Push

**Files:**
- `[MODIFY]` [README.md](README.md)
- `[MODIFY]` [cad-and-godot-ci.yml](.github/workflows/cad-and-godot-ci.yml)
- `[MODIFY]` [2026-12-22-dog-walk-potty-machines.md](docs/superpowers/plans/2026-12-22-dog-walk-potty-machines.md)
- `[NEW]` `docs/superpowers/plans/2026-12-22-wave2-engineering-packs.md`

**Interfaces:**
- Consumes: All modules and artifacts from Tasks 1–4.
- Produces:
  - Updated `README.md` with Engineering Packs section linking `docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md`, `docs/D02_D05_ENGINEERING_PACKS.md`, embedded `D02`/`D05` SVG safety schematics & DXF cut-sheet previews, and updated quick verification commands.
  - Hardened `.github/workflows/cad-and-godot-ci.yml`: downloads `godot.zip` to `/tmp/godot.zip`, verifies `8d106cbe6144c2dc7e881d61d2429c1a8a76e6b22ef48bd5e48dcf934953f71e  /tmp/godot_bin/Godot_v4.7.2-stable_linux.x86_64`, runs `sub_bom --check`, `safety_wiring --check`, and `dxf_packs --check` alongside unit, CAD, and Godot headless jobs.

- [ ] **Step 1:** Update `README.md`, `.github/workflows/cad-and-godot-ci.yml`, and clean up the archived Wave 1 plan copy (`docs/superpowers/plans/2026-12-22-dog-walk-potty-machines.md`) + save sanitized Wave 2 plan copy.
- [ ] **Step 2:** Re-capture Godot 4.7 screenshots (`capture_views.gd`) to verify raised Showroom plaques and `D03` outward explode visually, and run the complete local verification suite.
- [ ] **Step 3:** Dispatch a fresh-context whole-branch code reviewer across Wave 2 commits, fix any Critical/Important findings via RED→GREEN TDD, and re-run the full suite.
- [ ] **Step 4:** Push to `origin`, verify GitHub Actions CI passes green on GitHub, and update [walkthrough.md](../../README.md).

---

## Verification Plan

### Automated Tests

Run from `dog-walk-potty-machines`:

```bash
# 1. Zero-dependency stock Python unit tests (schemas, envelopes, STL->GLB, sub-BOMs, safety schematics)
PYTHONPATH=src python3 -m unittest discover -s tests/unit -v

# 2. All tracked JSON/Markdown/SVG/DXF parity validators (stdlib-only)
PYTHONPATH=src python3 -m dog_machines.ledger --check
PYTHONPATH=src python3 -m dog_machines.home_fit --check
PYTHONPATH=src python3 -m dog_machines.sub_bom --check
PYTHONPATH=src python3 -m dog_machines.safety_wiring --check
PYTHONPATH=src python3 -m dog_machines.dxf_packs --check

# 3. Non-mutating OpenSCAD 3D CAD + 2D DXF compilation, bounds, separation & fail-closed tests
PYTHONPATH=src python3 -m unittest discover -s tests/cad -v

# 4. Clean-cache Godot 4.7.2 headless verification (GLB buffer loading, D05 0W immunity, D03 +X explode, interlocks & HUD)
rm -rf godot/.godot
godot \
  --headless --audio-driver Dummy --path godot --script res://scripts/headless_verify.gd

# 5. Graphical Godot 4.7.2 screenshot smoke test (Xvfb + Mesa OpenGL)
xvfb-run -a godot \
  --rendering-driver opengl3 --audio-driver Dummy --path godot --script res://scripts/capture_views.gd
```

### Manual Verification

1. **DXF & SVG inspection:** Open `docs/schematics/d02_safety_schematic.svg`, `docs/schematics/d05_safety_schematic.svg`, and `docs/dxf_previews/{d02,d05}_plates_sheet.svg` in a browser or GitHub preview to verify clean typography, clear hardware-cutoff isolation domains, and readable 2D CNC/laser plate geometry; open `cad/dxf/d02_plates.scad` or `cad/dxf/d05_plates.scad` in OpenSCAD to confirm parametric 2D plate switching.
2. **Godot 4.7 interactive checks:** Open `godot/project.godot`, select `D05` and toggle `Power Loss` (confirm the `0 W` passive unit keeps working and reports passive immunity), select `D03` and scrub **Exploded View** (confirm the carbon fan moves outward `+X` instead of into the wall cabinet), and toggle **Showroom (All 6)** (confirm 3D plaques clear `D04`/`D06` rooftop turrets cleanly).
3. **GitHub Actions CI:** Confirm all 3 jobs pass green after push with SHA-256 Godot binary verification and all Wave 2 `--check` gates enabled.
