# Architecture — OpenSCAD → Python STL-to-GLB → Godot 4.7.2 Pipeline

> **Status Boundary:** `simulation_only: true` | `physical_operation_authorized: false` | `veterinary_or_animal_tested: false`.

## 1. End-to-End Data & Geometry Flow

1. **Parametric CAD (`cad/`):**
   - `cad/lib/common.scad`: reusable bevels, extrusion rails, leveling feet, rollers, and smooth `hull()` capsules.
   - `cad/lib/dog_envelope.scad`: small (~8 kg), medium (~22 kg), and large (~38 kg) canine silhouette dimensions and `dog_proxy_model(size)`.
   - `cad/lib/subsystems.scad`: shared dog-paced slat-mill deck, perforated drainage belt, gasketed rotary odor trapdoor + grate, sealed twist-bagger/urine drawer, warm-water wash + air-knife bar, negative-pressure carbon plenum blower, and splash shields.
   - `cad/machines/d01..d06_*.scad`: six distinct assemblies honoring a single CLI contract (`-D part="<name>"`, `-D dog_size="small|medium|large"`, `-D exploded=0..1`) with floor contact strictly at `Z = 0` mm.

2. **Zero-Dependency Python Pipeline (`src/dog_machines/`):**
   - `schemas.py`, `dog_envelopes.py`, `ledger.py`, `home_fit.py`: enforce the honest `status_boundary`, reject host paths and pricing strings, check dog clearance envelopes, and generate `machines/home-fit-summary.json`, `docs/HOME_FIT.md`, and `godot/data/catalog.json` (with `--check` CI parity).
   - `stl_to_glb.py`: parses binary STLs with fail-closed validation (rejects 0-triangle or truncated files), transforms OpenSCAD right-handed Z-up millimeters into Godot right-handed Y-up meters via `(x, y, z)_mm -> (x/1000, z/1000, -y/1000)_m` (`det = +1`, preserving outward CCW winding), offsets local vertices around each subassembly's declared mechanical `pivot_mm` (storing node `translation` in meters), recomputes unit face normals, and writes a spec-compliant multi-node glTF 2.0 `.glb`.
   - `scad_pipeline.py`: compiles all 8 standardized articulated parts (`frame`, `belt`, `potty_gate`, `waste_drawer`, `wash_bar`, `odor_fan`, `safety_guard`, `dog_proxy`) per machine, checks floor contact (`|min_z| <= 2.5 mm`) and bounding-box parity against `profile.json` (`±35 mm`), packs `godot/assets/models/d01..d06.glb`, and renders `renders/d01..d06.png`.

3. **Godot 4.7.2 Interactive Simulator (`godot/`):**
   - `catalog_loader.gd`: loads `res://data/catalog.json` and imports `.glb` scenes directly at runtime via `GLTFDocument.append_from_file()` + `generate_scene()`. Cross-script references use explicit `preload("res://scripts/...")` so a fresh clone with zero `.godot/` cache boots and passes headless verification cleanly.
   - `cycle_controller.gd`: deterministic phase state machine (`IDLE`, `WALK`, `POTTY_PAUSE`, `WASTE_CAPTURE`, `WASH_AND_DRY`, `ODOR_PURGE`, `FAULT_STOP`), safety interlocks, and simulated odor-index dynamics.
   - `machine_rig.gd`: binds all 8 named subassembly nodes from each `.glb`, animates mechanical joints around their OpenSCAD pivots, renders the green/red dog-clearance wireframe, and handles exploded/X-ray cutaway modes.
   - `airflow_visualizer.gd`, `camera_rig.gd`, `hud_controller.gd`, `main.gd`: studio lighting, airflow/odor streamline visualization, orbital camera, engineering HUD, and 2×3 Showroom layout.
   - `headless_verify.gd` & `capture_views.gd`: automated headless assertions and `xvfb-run` Mesa OpenGL screenshot verification.

## 2. Fault traces and Godot playback

[`safety_hil.py`](../src/dog_machines/safety_hil.py) produces the [simulation ledger](../machines/safety-hil-report.json), timing diagrams and [verification guide](SAFETY_HIL_VERIFICATION.md). For D06, [`d06_hil.py`](../src/dog_machines/d06_hil.py) checks the commercial netlist against its blueprint and runs one case per failure mode. It evaluates the complete run at 1 ms intervals before retaining plot samples. Samples on both sides of each switching event preserve its timing.

[`home_fit.py`](../src/dog_machines/home_fit.py) validates the report before copying the traces into the Godot catalog. D06 includes discrete signal keys and absolute event times. [`hil_console_panel.gd`](../godot/scripts/hil_console_panel.gd) holds each discrete value until its next sample and interpolates continuous channels. The graph and the 3D shutter use the same sample, including during reverse scrubbing. The shutter is a playback overlay attached to the wash bar. The tracked OpenSCAD geometry and parts list stay unchanged.

To refresh the agent-run simulation and catalog together, run the following commands from the project root.

```bash
PYTHONPATH=src python3 -m dog_machines.safety_hil --build
PYTHONPATH=src python3 -m dog_machines.home_fit
PYTHONPATH=src python3 -m dog_machines.safety_hil --check
PYTHONPATH=src python3 -m dog_machines.home_fit --check
```
