# Dog Walk & Potty Machines (`dog-walk-potty-machines`) — Implementation Plan

> **For agentic workers:** Once approved, execute task-by-task using `superpowers:executing-plans` (Native) or `superpowers:subagent-driven-development` (Subagent-driven). Steps use checkbox (`- [ ]`) syntax for tracking.

## Goal Description

Create a new standalone personal hobby & learning repository at `dog-walk-potty-machines` (and publish it to GitHub under `dylanstechmann/dog-walk-potty-machines`), modeled on the comparative architecture and honest engineering-study discipline of [diaper-changing-machines](https://github.com/dylanstechmann/diaper-changing-machines/blob/main/README.md) but purpose-built for **indoor dog exercise, odor-controlled urination/defecation, and clean washdown/paw-care** using **OpenSCAD** and **Godot 4.7.2**.

The repository delivers:
1. **Six Distinct Parametric OpenSCAD Machine Concepts (`D01`–`D06`)** sharing reusable canine mechanical subsystems (dog-paced slat-mill, perforated washdown belt, gasketed rotary waste seal, twist-bagger cassette, sloped urine separator, splash walls, wash/air-knife bar, activated-carbon negative-pressure plenum, and parametric small/medium/large dog envelopes).
2. **Zero-Dependency Stock Python 3.12 Pipeline (`src/dog_machines/`):** Compiles OpenSCAD subassemblies to binary STL, validates bounding boxes and doorway/clearance/safety constraints, converts multi-part STLs into named-node glTF 2.0 `.glb` files (OpenSCAD Z-up mm → Godot Y-up meters with PBR materials), generates PNG renders, and produces a two-track Residential Home-Fit & Odor/Safety Scorecard (`machines/home-fit-summary.json` + `docs/HOME_FIT.md`).
3. **Interactive Godot 4.7.2 3D Simulator & Showroom (`godot/`):** Loads the compiled OpenSCAD `.glb` models directly at runtime via `GLTFDocument`, letting the user inspect all 6 machines side-by-side in a Showroom or dive into any single machine to animate the full **Walk → Potty Pause → Waste Capture/Seal → Wash & Dry → Odor Purge** cycle, switch dog sizes (`Small 8 kg` / `Medium 22 kg` / `Large 38 kg`), scrub exploded/cutaway views, visualize negative-pressure airflow/odor particles, and test hardware safety interlocks (occupancy lock, paw/tail guard trip, power loss, odor fan off).

> [!NOTE]
> **Honest Status Boundary (matching `diaper-changing-machines` and `workspace AGENTS.md`):**
> All CAD models, Home-Fit/odor scorecards, and Godot simulations are **AI-assisted personal hobby concept studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`). No machine has been fabricated or safety-tested with live animals.

---

> **Archive Status:** Completed in Wave 1 (`e4fa21a`). Pre-approval questions below were resolved during Wave 1 approval (`public` GitHub repo, Option 1 interactive Godot simulator, Native execution).

## Historical User Review Decisions (Resolved)

> [!IMPORTANT]
> **Please confirm these four decisions before execution starts:**
> 1. **Repository name & GitHub visibility:** Create local `dog-walk-potty-machines` and push to **`https://github.com/dylanstechmann/dog-walk-potty-machines`** as **`public`** (matching all other repos under `dylanstechmann`), or would you prefer **`private`** or a different repo name?
> 2. **Godot experience (assumed Option 1):** Plan builds the **interactive animated cycle & fault simulator + 6-machine showroom toggle** (rather than a static showroom only). Confirm this matches what you want.
> 3. **Tracked `.glb` models in Git:** Plan commits the compiled OpenSCAD `.glb` models (`godot/assets/models/d01..d06.glb`, ~1.5 MB total) so opening `godot/project.godot` works immediately after `git clone` without running OpenSCAD first, while ignoring scratch STLs under `builds/`.
> 4. **Execution approach:** Choose **Native** (recommended — see Open Questions) or **Subagent-driven**.

## Open Questions

- **GitHub visibility:** Should `dylanstechmann/dog-walk-potty-machines` be created as `public` (default across your GitHub account) or `private`?
- **Execution method:** Would you prefer **Native** execution in this session (recommended here because the OpenSCAD part IDs, Python STL→GLB schema, JSON profiles, and Godot node bindings are tightly coupled across 6 sequential tasks) or **Subagent-driven** (fresh subagent + reviewer per task)?

---

## Approaches Considered

| Approach | Summary | Trade-offs | Decision |
|---|---|---|---|
| **1. Modular OpenSCAD → Pure-Python STL-to-GLB → Godot 4.7.2 Articulated Simulator** | OpenSCAD exports each named mechanical subassembly as binary STL; zero-dependency Python 3.12 checks geometry and packs multi-node `.glb` files with PBR materials and pivot transforms; Godot loads `.glb` at runtime via `GLTFDocument` to animate cycles, faults, and showroom views. | Slightly cleaner/blockier CSG forms than sculpted Blender meshes, **but** 100% CAD-to-sim fidelity, zero pip dependencies, instant `openscad` + `godot` CI reproducibility. | **Selected** |
| **2. Separate Unlinked OpenSCAD + Procedural Godot Primitives** | Write OpenSCAD reference files separately while re-building approximate shapes with Godot `BoxMesh`/`CylinderMesh`. | Faster initial Godot visuals, **but** CAD and Godot diverge immediately; breaks the core OpenSCAD + Godot workflow. | Rejected |
| **3. Heavy Python Mesh/Physics Stack (`trimesh`, `pygltflib`, MuJoCo)** | Add external Python packages to process OpenSCAD meshes and run a separate physics engine. | Unnecessary environment/wheel overhead when OpenSCAD 2021.01, stock Python 3.12, and Godot 4.7.2 are already installed and cover the entire stack cleanly. | Rejected |

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph CAD["OpenSCAD Parametric CAD (cad/)"]
        LIB["lib/common.scad, dog_envelope.scad, subsystems.scad"]
        M["machines/d01..d06_*.scad"]
        LIB --> M
    end

    subgraph PY["Zero-Dep Python 3.12 Pipeline (src/dog_machines/)"]
        SCAD["scad_pipeline.py: STL export, bounds check, STL->GLB packer"]
        VAL["schemas.py, dog_envelopes.py, ledger.py, home_fit.py"]
        SCAD --> VAL
    end

    subgraph DATA["Tracked Artifacts"]
        PROF["machines/d01..d06/profile.json & README.md"]
        SCORE["machines/home-fit-summary.json & docs/HOME_FIT.md"]
        GLB["godot/assets/models/d01..d06.glb + renders/d01..d06.png"]
    end

    subgraph GODOT["Godot 4.7.2 Interactive Simulator (godot/)"]
        LOAD["catalog_loader.gd & machine_rig.gd (GLTFDocument runtime loader)"]
        SIM["cycle_controller.gd (Walk/Potty/Seal/Wash/Purge + Faults)"]
        UI["hud_controller.gd + camera_rig.gd (Single & Showroom)"]
        LOAD --> SIM --> UI
    end

    M --> SCAD
    SCAD --> GLB
    VAL --> PROF
    VAL --> SCORE
    GLB --> LOAD
    PROF --> LOAD
    SCORE --> UI
```

### Six Machine Concepts (`D01`–`D06`)

| ID | Name | Track / Target Tier | Walking Mechanism | Waste & Odor Architecture | Supported Dogs | Key Trade-off |
|---|---|---|---|---|---|---|
| **D01** | Rear Potty-Dock Slat-Mill | Track 1 / **Tier A** | Dog-paced curved slat-mill (`0.00 kg` overhead mass, magnetic brake) | Rear stationary grate + splash wings, gasketed rotary drop-gate → twist-seal bagger, sloped urine bottle, exit paw rinse | Small, Medium, Large | Longest home footprint (~`1.06 m^2`), simplest cleaning separation |
| **D02** | Under-Deck Washdown Belt *(Home Flagship)* | Track 1 / **Tier A** | Micro-perforated drainage slat-belt (`0.00 kg` overhead mass, stops for potty) | Under-deck solid scraper → sealed bag hopper, warm-water wash bar, low-noise air-knife, continuous negative-pressure carbon sump | Small, Medium, Large | Most compact full-size automated footprint (~`0.99 m^2`); higher internal part count |
| **D03** | Wall-Mount Fold-Away Station | Track 1 / **Tier A** | Gas-strut damped fold-down dog-paced slat deck (`280 mm` stowed depth) | Telescoping splash wings + slide-out gasketed potty drawer + wall-cabinet carbon scrubber | Small, Medium *(Large out of envelope)* | Saves hallway space; requires wall studs and excludes `38 kg` large dogs |
| **D04** | Enclosed Carbon-Pod Booth | Track 1 / **Tier B** | Enclosed dog-paced slat deck + clear viewing window + tall splash walls | Self-rinsing floor grate + top dual-stage HEPA / `2.5 kg` activated-carbon exhaust plenum | Small, Medium, Large | Strongest odor/acoustic containment, but **Tier B** (`92 kg` > `80 kg` rollable cap, `1.15 kg` overhead damper/fan mass) |
| **D05** | Zero-Electronics Passive Gravity-Slat Unit | Track 2 / **Tier A** *(0 W)* | Pure dog-powered curved slat-mill with passive eddy-current drag (`~42 dBA`) | Foot-pedal airtight rotary waste trapdoor → charcoal-lined bin + passive urine siphon + manual squeegee wash cassette | Small, Medium, Large | Zero motors/electricity (`0 W`), lowest cost & quietest; manual pedal + tray dump |
| **D06** | Commercial Multi-Dog Washdown Tunnel | Commercial / **Tier C** | Heavy-duty stainless conveyor slat deck (`2100 × 940 mm`, `165 kg`) | Plumbed hot-water flush + floor-drain macerator interface + empty-bay interlocked UV-C dry cycle | Small, Medium, Large | Honest non-home **Tier C** benchmark (fails `760 mm` doorway, requires facility drain) |

---

## Global Constraints

- **Tech stack & versions:** OpenSCAD `2021.01` (`openscad`), stock Python `3.12` (zero third-party runtime dependencies in `src/dog_machines/` and `tests/`), Godot `4.7.2` (`GL Compatibility` renderer, `config_version=5`).
- **Workspace isolation:** All files created strictly inside `dog-walk-potty-machines`. Zero edits to `diaper-changing-machines` or any sibling repository.
- **Coordinate convention:** OpenSCAD uses right-handed **Z-up, millimeters** (`+X` dog forward/length, `+Y` machine width, `+Z` up with floor at `Z = 0`). STL→GLB conversion applies `(x, y, z)_mm -> (x/1000, z/1000, -y/1000)_m` (exact right-handed `det = +1` rotation around X by `-90°` + `0.001` scale so triangle winding stays outward-facing and Godot floor is `Y = 0`).
- **Honest framing & hygiene:** Required `status_boundary` keys on every machine profile and summary JSON; zero fabricated currency/pricing strings (`$`, `USD`, `EUR`, `GBP`); zero host paths (`host-workspace-path`, `host-home-path`) in tracked JSON/docs; all physical safety ratings explicitly `unmeasured` on hardware.
- **Home-Fit published gates (zero hidden weights):**
  - Doorway pass: `stowed_min_dim_mm <= 760.0` AND `stowed_mid_dim_mm <= 1980.0`
  - Home deployed area cap: `<= 1.60 m^2`
  - Home rollable mass cap: `<= 80.0 kg`
  - Overhead moving mass cap: `<= 0.75 kg`
  - Indoor acoustic cap: `<= 58.0 dBA`
  - Odor containment tier: `high` (Track 1) or `medium`/`high` (Track 2)

## Review Focus

1. **OpenSCAD → Godot coordinate/winding fidelity:** Verify `(x, y, z)_mm -> (x/1000, z/1000, -y/1000)_m` preserves positive signed volume / outward face normals and places frame base at `min_y == 0.0 ± 0.001 m` (*pinned in Task 2 unit test*).
2. **Occupancy safety interlock under fault/override:** Attempting `WASTE_CAPTURE` or `WASH_AND_DRY` while `dog_present == true` (or toggling occupancy on mid-wash) must immediately halt moving waste/wash parts and report `interlock_blocked == true` (*pinned in Task 5 Godot headless test*).
3. **Out-of-envelope dog sizing (`large_38kg` on `D03`):** Both Python envelope validation and Godot HUD must explicitly flag `out_of_envelope` with exact overflow millimeters rather than silently passing (*pinned in Task 1 & Task 5 tests*).
4. **Fail-closed OpenSCAD empty/corrupt STL export:** A missing or empty `-D part=` selection must raise a hard build error (`exit != 0`) and never emit a broken `.glb` (*pinned in Task 2 & Task 3 tests*).
5. **Fresh-clone Godot runtime loading (no `.godot/` import cache):** Godot headless verification must load all 6 `.glb` models via `GLTFDocument` from a clean directory without pre-existing `.godot/` cache and verify every expected articulated node exists (*pinned in Task 5 & Task 6 verification*).

---

## Proposed Changes

### Task 1: Repository Scaffold, Dog Envelopes, Schemas, Profiles & Home-Fit Scorecard

**Files:**
- `[NEW]` `pyproject.toml`
- `[NEW]` `.gitignore`
- `[NEW]` `AGENTS.md`
- `[NEW]` `configs/dog_envelopes.json`
- `[NEW]` `src/dog_machines/__init__.py`
- `[NEW]` `src/dog_machines/schemas.py`
- `[NEW]` `src/dog_machines/dog_envelopes.py`
- `[NEW]` `src/dog_machines/ledger.py`
- `[NEW]` `src/dog_machines/home_fit.py`
- `[NEW]` `machines/d01..d06/profile.json`
- `[NEW]` `machines/d01..d06/README.md`
- `[NEW]` `machines/home-fit-summary.json`
- `[NEW]` `docs/HOME_FIT.md`
- `[NEW]` `tests/unit/test_schemas_and_home_fit.py`

**Interfaces:**
- Consumes: none (foundation layer).
- Produces:
  - `REQUIRED_STATUS_BOUNDARY: dict[str, bool]` and `validate_status_boundary(obj, source)` in `schemas.py`
  - `load_dog_envelopes(path) -> dict[str, DogEnvelope]` and `check_dog_fit(profile, envelope) -> DogFitResult` in `dog_envelopes.py`
  - `EXPECTED_MACHINE_IDS = ("d01", "d02", "d03", "d04", "d05", "d06")` and `validate_all_profiles(repo_root) -> dict[str, dict]` in `ledger.py`
  - `evaluate_home_fit(profiles, envelopes) -> dict` and CLI `python3 -m dog_machines.home_fit [--check]` in `home_fit.py`

- [ ] **Step 1:** Initialize git repo at `dog-walk-potty-machines` (`git init -b main`), create `pyproject.toml`, `.gitignore` (ignoring `builds/`, `godot/.godot/`, `__pycache__/`, `.pytest_cache/`), and repo-local `AGENTS.md` with honest-framing guardrails.
- [ ] **Step 2:** Write failing unit tests in `tests/unit/test_schemas_and_home_fit.py` asserting:
  - `REQUIRED_STATUS_BOUNDARY` rejects missing/flipped flags (`simulation_only=False`, `veterinary_or_animal_tested=True`).
  - `check_dog_fit` returns `fits=True` for `small_8kg`/`medium_22kg`/`large_38kg` on `d01`/`d02`/`d04`/`d05`/`d06`, and returns `fits=False` with exact positive `length_overflow_mm` and `weight_overflow_kg` for `large_38kg` on `d03`.
  - `evaluate_home_fit` classifies `d01, d02, d03` as Track 1 Tier A, `d05` as Track 2 Tier A (`0 W`), `d04` as Track 1 Tier B (flags: `mass_gt_80kg`, `overhead_moving_mass_gt_0.75kg`), and `d06` as Tier C Commercial (flags: `doorway_width_gt_760mm`, `deployed_area_gt_1.60m2`, `commercial_plumbing_required`).
  - Host path and forbidden-currency scanners reject `<workspace>/` and `$499` / `USD`.
- [ ] **Step 3:** Run `PYTHONPATH=src python3 -m unittest discover -s tests/unit -v` and confirm failure (`ModuleNotFoundError`).
- [ ] **Step 4:** Implement `configs/dog_envelopes.json`, `schemas.py`, `dog_envelopes.py`, `ledger.py`, `home_fit.py`, and all 6 `machines/d01..d06/{profile.json,README.md}` files.
- [ ] **Step 5:** Generate `machines/home-fit-summary.json` and `docs/HOME_FIT.md` via `PYTHONPATH=src python3 -m dog_machines.home_fit`, verify `--check` passes, and run unit tests to verify PASS.
- [ ] **Step 6:** Commit (`feat: initialize dog-walk-potty-machines profiles, dog envelopes, and Home-Fit scorecard`).

---

### Task 2: Pure-Python Binary STL Parser & Multi-Node glTF 2.0 `.glb` Assembler

**Files:**
- `[NEW]` `src/dog_machines/stl_to_glb.py`
- `[NEW]` `src/dog_machines/scad_pipeline.py`
- `[NEW]` `tests/unit/test_stl_to_glb.py`

**Interfaces:**
- Consumes: `EXPECTED_MACHINE_IDS`, `validate_all_profiles` from Task 1.
- Produces:
  - `PartSpec(name: str, stl_path: Path, rgba: tuple[float, float, float, float], metallic: float, roughness: float, pivot_mm: tuple[float, float, float], explode_dir_mm: tuple[float, float, float])`
  - `parse_binary_stl(path: Path) -> StlMesh` (raises `ValueError` on 0-triangle or truncated STL)
  - `build_glb_from_parts(parts: list[PartSpec], output_glb: Path) -> GlbBuildReport` (pure stdlib glTF 2.0 packer: applies `(x,y,z)_mm -> (x/1000, z/1000, -y/1000)_m`, centers each part around its declared `pivot_mm` and stores node `translation` in meters so Godot rotates/translates articulated parts around their exact mechanical joints, preserves positive winding and flat/recomputed outward normals, embeds `extras.explode_offset_m` and `extras.bounds_mm` on every node)
  - `compile_machine_scad(machine_id: str, repo_root: Path, render_png: bool = True) -> MachineBuildReceipt` and CLI `python3 -m dog_machines.scad_pipeline [--machine d01|all] [--check-bounds] [--render-png]`

- [ ] **Step 1:** Write failing unit tests in `tests/unit/test_stl_to_glb.py` testing:
  - Synthetic 12-triangle binary STL cube `[0..100, -50..50, 0..200]` mm converts to a valid `.glb` (`glTF` magic `0x46546C67`, version `2`, valid JSON chunk + BIN chunk padding to 4 bytes).
  - Coordinate transform verifies Godot bounds are `x in [0.0, 0.1]`, `y in [0.0, 0.2]` (floor contact `min_y == 0.0`), `z in [-0.05, 0.05]` and triangle signed volume stays strictly positive (outward normals preserved).
  - Non-zero `pivot_mm` sets the glTF node `translation` in meters and offsets local vertex coordinates so local origin sits at the mechanical hinge/axle.
  - Empty (0-triangle) or truncated STL raises `ValueError` (fail-closed Review Focus #4).
- [ ] **Step 2:** Run `PYTHONPATH=src python3 -m unittest tests/unit/test_stl_to_glb.py -v` and confirm failure.
- [ ] **Step 3:** Implement `src/dog_machines/stl_to_glb.py` and `src/dog_machines/scad_pipeline.py` (including OpenSCAD subprocess runner, bounding-box parity check against `profile.json` footprint ±5%, and `xvfb-run -a openscad` isometric PNG preview generator).
- [ ] **Step 4:** Run unit tests and confirm PASS.
- [ ] **Step 5:** Commit (`feat: add zero-dependency binary STL-to-GLB assembler and OpenSCAD build pipeline`).

---

### Task 3: Shared OpenSCAD Subsystem Library & Machine Concepts `D01`–`D03` (Tier A Automated)

**Files:**
- `[NEW]` `cad/lib/common.scad`
- `[NEW]` `cad/lib/dog_envelope.scad`
- `[NEW]` `cad/lib/subsystems.scad`
- `[NEW]` `cad/machines/d01_rear_dock_mill.scad`
- `[NEW]` `cad/machines/d02_underdeck_washdown.scad`
- `[NEW]` `cad/machines/d03_wallmount_foldaway.scad`
- `[NEW]` `tests/cad/test_scad_d01_d03.py`

**Interfaces:**
- Consumes: `scad_pipeline.py` from Task 2; `dog_envelopes.json` dimensions from Task 1.
- Produces:
  - Standard OpenSCAD CLI contract for every `d0X_*.scad`:
    - `-D part="frame"|"belt"|"potty_gate"|"waste_drawer"|"wash_bar"|"odor_fan"|"safety_guard"|"dog_proxy"|"assembly"`
    - `-D dog_size="small"|"medium"|"large"` (default `"medium"`)
    - `-D exploded=0..1` (default `0`, for OpenSCAD previews)
  - Compiled `godot/assets/models/{d01,d02,d03}.glb` and `renders/{d01,d02,d03}.png`

**Mechanical Detail Pin:**
- `subsystems.scad` provides reusable parametric modules: `slat_mill_deck(...)` (individual beveled slats with `<= 4 mm` gap, end rollers, side skirts), `perforated_drain_belt(...)`, `splash_shield_walls(...)` (clear height `>= leg_lift_height + 60 mm`), `rotary_odor_gate(...)` (cylindrical silicone-gasketed drum trapdoor), `twist_bag_cassette(...)`, `sloped_urine_pan(...)`, `wash_and_airknife_bar(...)`, `carbon_plenum_blower(...)` (with impeller & pleated filter housing), `paw_rinse_grate(...)`, and `articulated_dog_proxy(size)` (torso, head, ears, 4 legs, tail at realistic proportions).
- Every machine places its base strictly at `Z = 0` with `X` centered on the walking/potty axis and `Y` symmetric around `0`.
- `D01` builds an open curved slat-mill leading to a distinct rear recessed potty grate, removable side splash walls, under-dock rotary trapdoor + twist-bagger drawer, urine bottle bay, and exit paw-rinse tray.
- `D02` builds a sleek low-profile rectangular frame (`<= 720 mm` wide) with perforated drainable slat-belt, under-deck stainless scraper & sealed bagger drawer, warm-water wash/air-knife manifold below the deck, and rear negative-pressure carbon blower box (`0.00 kg` overhead moving mass).
- `D03` builds a wall-mounted French-cleat cabinet with vertical carbon filter tower, hinged fold-down slat deck with twin gas struts, telescoping splash wings, and slide-out gasketed potty drawer.

- [ ] **Step 1:** Write `tests/cad/test_scad_d01_d03.py` verifying OpenSCAD compiles every required part of `d01`, `d02`, `d03` into non-empty binary STLs, `scad_pipeline.compile_machine_scad` outputs valid `.glb` and `.png` files, overall bounding boxes match `profile.json` deployed footprint within `±30 mm`, `min_z` sits on floor (`|min_z| <= 2 mm`), and an invalid `part="nonexistent"` fails closed.
- [ ] **Step 2:** Run `PYTHONPATH=src python3 -m unittest tests/cad/test_scad_d01_d03.py -v` and confirm failure.
- [ ] **Step 3:** Implement `cad/lib/{common,dog_envelope,subsystems}.scad` and `cad/machines/{d01,d02,d03}_*.scad`, then run `PYTHONPATH=src python3 -m dog_machines.scad_pipeline --machine d01,d02,d03 --render-png`.
- [ ] **Step 4:** Visually inspect `renders/d01.png`, `renders/d02.png`, `renders/d03.png` with `read_file` to verify clean geometry, no floating parts, and clear silhouette differentiation; run `test_scad_d01_d03.py` to confirm PASS.
- [ ] **Step 5:** Commit (`feat(cad): add OpenSCAD subsystem library and D01-D03 Tier A machine concepts`).

---

### Task 4: OpenSCAD Machine Concepts `D04`–`D06` (Carbon-Pod, Zero-Electronics Passive, Commercial Tunnel)

**Files:**
- `[NEW]` `cad/machines/d04_carbon_pod_booth.scad`
- `[NEW]` `cad/machines/d05_passive_gravity_slat.scad`
- `[NEW]` `cad/machines/d06_commercial_tunnel.scad`
- `[NEW]` `tests/cad/test_scad_d04_d06.py`
- `[MODIFY]` `godot/assets/models/{d04,d05,d06}.glb` *(generated)*
- `[MODIFY]` `renders/{d04,d05,d06}.png` *(generated)*

**Interfaces:**
- Consumes: `cad/lib/*.scad` from Task 3; `scad_pipeline.py` from Task 2.
- Produces: Same standardized 8-part OpenSCAD CLI contract, compiled `godot/assets/models/{d04,d05,d06}.glb`, and `renders/{d04,d05,d06}.png`.

**Mechanical Detail Pin:**
- `D04`: Semi-enclosed walk-through carbon-pod booth with entry ramp, arch shell with clear viewing cutouts, full-height washable splash walls, slat deck + rear self-rinsing grate, and top dual-stage HEPA/carbon exhaust turret.
- `D05`: Purely mechanical zero-electronics curved gravity slat-mill with birch/aluminum frame, mechanical eddy-current brake disc, rear grate + visible side foot-pedal linkage driving the airtight rotary trapdoor into a sealed charcoal bin, plus hand-pull squeegee wash bar (explicit `odor_fan` node replaced by passive charcoal chimney cartridge so the node contract stays uniform and clearly labeled `passive_vent`).
- `D06`: Wide heavy-duty stainless commercial tunnel (`940 mm` wide — honestly failing `760 mm` doorway), dual side inspection panels, continuous washdown trough, overhead interlocked UV-C sanitizer hood, and plumbed drain manifold.

- [ ] **Step 1:** Write `tests/cad/test_scad_d04_d06.py` with the same geometry, bounding-box parity, floor contact, and fail-closed checks (plus asserting `d06` compiled width `> 760 mm` matching its Tier C doorway failure).
- [ ] **Step 2:** Run `PYTHONPATH=src python3 -m unittest tests/cad/test_scad_d04_d06.py -v` and confirm failure.
- [ ] **Step 3:** Implement `d04`, `d05`, `d06` `.scad` models and compile `.glb` + `.png` via `scad_pipeline.py`.
- [ ] **Step 4:** Visually inspect `renders/d04.png`, `renders/d05.png`, `renders/d06.png` via `read_file` and run `test_scad_d04_d06.py` to confirm PASS.
- [ ] **Step 5:** Commit (`feat(cad): add D04 carbon-pod, D05 passive mechanical, and D06 commercial tunnel OpenSCAD concepts`).

---

### Task 5: Godot 4.7.2 Interactive Cycle Simulator, Odor/Safety Interlocks & 6-Machine Showroom

**Files:**
- `[NEW]` `godot/project.godot`
- `[NEW]` `godot/scenes/main.tscn`
- `[NEW]` `godot/scripts/catalog_loader.gd`
- `[NEW]` `godot/scripts/machine_rig.gd`
- `[NEW]` `godot/scripts/cycle_controller.gd`
- `[NEW]` `godot/scripts/airflow_visualizer.gd`
- `[NEW]` `godot/scripts/camera_rig.gd`
- `[NEW]` `godot/scripts/hud_controller.gd`
- `[NEW]` `godot/scripts/main.gd`
- `[NEW]` `godot/scripts/headless_verify.gd`
- `[NEW]` `godot/scripts/capture_views.gd`
- `[NEW]` `godot/data/catalog.json` *(synced by Python from `machines/` + `configs/dog_envelopes.json` so Godot reads one self-contained `res://data/catalog.json`!)*

**Interfaces:**
- Consumes: `godot/assets/models/d01..d06.glb` from Tasks 3–4; `godot/data/catalog.json` exported by `src/dog_machines/home_fit.py` (add `--export-godot-catalog` flag).
- Produces:
  - Playable Godot 4.7.2 app (`res://scenes/main.tscn`) with `GL Compatibility` renderer.
  - `CycleController` state machine (`IDLE`, `WALK`, `POTTY_PAUSE`, `WASTE_CAPTURE`, `WASH_AND_DRY`, `ODOR_PURGE`, `FAULT_STOP`) with explicit safety interlock invariants:
    - `dog_present == true` forces `wash_active = false`, `scraper_active = false`, `gate_open = false` (`interlock_blocked = true` if cleaning is requested while occupied).
    - `paw_guard_tripped == true` or `power_loss == true` sets `belt_speed_mps = 0.0` immediately.
    - `odor_fan_off == true` degrades simulated room odor index (rising slower on high-seal machines like `D02`/`D04`, faster if waste gate unsealed) and shifts airflow particles from blue-cyan inward capture to amber escaping plume.
  - `MachineRig` binds named nodes from each `.glb` (`frame`, `belt`, `potty_gate`, `waste_drawer`, `wash_bar`, `odor_fan`, `safety_guard`, `dog_proxy`), applies smooth exploded-view offset vectors, cutaway transparency on `frame`/`safety_guard`, dog-size scaling + clearance wireframe box (`green` if fits, `red` if `out_of_envelope`), and per-phase kinematics (slat oscillation/belt motion, dog trot bob + potty squat/leg-lift pose, rotary gate rotation, waste drawer slide, wash bar traverse, fan rotation).
  - `Showroom` mode arranges all 6 `.glb` models in a 2×3 studio grid with floating 3D Tier A / B / C labels and click-to-focus selection.
  - `headless_verify.gd`: automated Godot `--headless` verification suite checking all 6 `.glb` loads, subassembly node names, cycle transitions, occupancy safety interlock, `D03` large-dog `out_of_envelope` warning, and power-loss / paw-guard stops (exits `0` on pass, non-zero on any failure).

- [ ] **Step 1:** Extend `src/dog_machines/home_fit.py` with `export_godot_catalog(repo_root)` writing `godot/data/catalog.json` (plus parity check in `--check` and unit test).
- [ ] **Step 2:** Create `godot/project.godot` and `godot/scripts/headless_verify.gd` first (TDD test harness for Godot!) and run `$GODOT --headless --path godot --script res://scripts/headless_verify.gd` to verify it fails before scripts exist.
- [ ] **Step 3:** Implement `catalog_loader.gd`, `machine_rig.gd`, `cycle_controller.gd`, `airflow_visualizer.gd`, `camera_rig.gd`, `hud_controller.gd`, `main.gd`, and `scenes/main.tscn`.
- [ ] **Step 4:** Run `headless_verify.gd` on a clean Godot project (no `.godot/` cache) and confirm all checks PASS (`exit 0`).
- [ ] **Step 5:** Implement `capture_views.gd` and run under `xvfb-run -a $GODOT --path godot --rendering-driver opengl3 --audio-driver Dummy` to capture real Godot 3D screenshots (`renders/godot_showroom.png`, `renders/godot_d02_walk.png`, `renders/godot_d02_exploded.png`, `renders/godot_d03_large_warning.png`), inspect them with `read_file` to verify lighting, camera framing, HUD legibility, and zero visual glitches!
- [ ] **Step 6:** Commit (`feat(godot): add interactive 3D cycle simulator, safety interlocks, and 6-machine showroom`).

---

### Task 6: Documentation, CI Workflow, Full Verification & GitHub Repository Creation

**Files:**
- `[NEW]` `README.md`
- `[NEW]` `docs/ARCHITECTURE.md`
- `[NEW]` `docs/SAFETY_AND_ODOR_DESIGN.md`
- `[NEW]` `docs/superpowers/plans/2026-12-22-dog-walk-potty-machines.md`
- `[NEW]` `.github/workflows/cad-and-godot-ci.yml`

**Interfaces:**
- Consumes: All modules, OpenSCAD models, Godot scripts, and renders from Tasks 1–5.
- Produces: Complete user-facing `README.md` (with concept table, honest `simulation_only` framing, Open-Source Software Credits for OpenSCAD, Godot, Python, and quick-run commands), SHA-pinned GitHub Actions CI running stdlib unit tests + Home-Fit `--check` + OpenSCAD compilation check + Godot headless verification, and published GitHub repo under `dylanstechmann`.

- [ ] **Step 1:** Write `README.md`, `docs/ARCHITECTURE.md`, `docs/SAFETY_AND_ODOR_DESIGN.md`, and `.github/workflows/cad-and-godot-ci.yml` (SHA-pinned `actions/checkout` + `ubuntu-24.04` OpenSCAD + Python + Godot headless verification).
- [ ] **Step 2:** Run the complete local verification suite end-to-end (unit tests, CAD tests, `--check` ledger/Home-Fit/catalog parity, Godot headless verification, and secret/host-path cleanliness check).
- [ ] **Step 3:** Commit docs & CI (`docs: add README, architecture/safety docs, and GitHub Actions CI`), then create the GitHub repository (`gh repo create dylanstechmann/dog-walk-potty-machines --<public|private> --source dog-walk-potty-machines --push`) once visibility is confirmed, and verify CI / remote state.

---

## Verification Plan

### Automated Tests

Run from `dog-walk-potty-machines`:

```bash
# 1. Zero-dependency stock Python unit tests (schemas, dog envelopes, Home-Fit, STL->GLB math & fail-closed checks)
PYTHONPATH=src python3 -m unittest discover -s tests/unit -v

# 2. Ledger, Home-Fit scorecard, and Godot catalog parity check
PYTHONPATH=src python3 -m dog_machines.ledger --check
PYTHONPATH=src python3 -m dog_machines.home_fit --check

# 3. OpenSCAD compilation, bounding-box parity, floor contact, and fail-closed CAD tests (all 6 concepts D01-D06)
PYTHONPATH=src python3 -m unittest discover -s tests/cad -v

# 4. Godot 4.7.2 headless verification (fresh cache check, all 6 GLB loads, articulated nodes, cycle phases & safety interlocks)
rm -rf godot/.godot
godot \
  --headless --audio-driver Dummy --path godot --script res://scripts/headless_verify.gd

# 5. Godot 4.7.2 graphical render smoke test (capturing showroom + active cycle screenshots via Xvfb + Mesa OpenGL)
xvfb-run -a godot \
  --rendering-driver opengl3 --audio-driver Dummy --path godot --script res://scripts/capture_views.gd
```

### Manual Verification

1. **OpenSCAD GUI inspection:** Open any `cad/machines/d01..d06_*.scad` file in OpenSCAD, preview (`F5`) or render (`F6`), and toggle `dog_size` (`"small"`, `"medium"`, `"large"`) and `exploded` (`0` → `1`) in the Customizer / top parameters to confirm clean parametric updates.
2. **Godot 4.7 Editor / Runtime walkthrough:** Open `godot/project.godot` in Godot 4.7+, press Play (`F5`), and verify:
   - Switching `D01`–`D06` and toggling **Showroom View** displays all 6 OpenSCAD-built machines cleanly with orbiting camera controls.
   - Running **Auto Cycle** smoothly animates `WALK` → `POTTY_PAUSE` → `WASTE_CAPTURE` → `WASH_AND_DRY` → `ODOR_PURGE` with visible airflow/odor particles.
   - Switching to `Large (38 kg)` on `D03` immediately highlights the red out-of-envelope clearance box and HUD warning.
   - Enabling `Occupancy Override` while clicking `Wash & Dry` blocks wash/scraper movement and raises the safety interlock indicator.
   - Toggling `Odor Fan Off` visibly raises simulated odor ppm and switches the airflow particles to an amber warning plume.
3. **GitHub repo check:** Confirm `https://github.com/dylanstechmann/dog-walk-potty-machines` has all branches/commits pushed cleanly and GitHub Actions CI passes.
