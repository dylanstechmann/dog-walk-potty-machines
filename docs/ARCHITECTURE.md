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
   - `belts.py`, `fold_deck.py`: one place for each machine’s belt (slat count, slat weight, roller positions) and for the springs that lift D03’s deck. The parts lists, packs, manuals and safety simulation read from them. Tests compare them with the 3D models, the cutting plates and the Godot rig.
   - `wash_controller.py`, `wash_sweep.py`: the rules for starting a wash on D01–D04 and D06, and a check that tries every order of events on them (including D06's manual `RST1` `KSAFE1` reset `ready` latch). The manuals and the safety simulation read the rules. The viewer does not run them. It only says how long a real machine waits.
   - `stl_to_glb.py`: parses binary STLs with fail-closed validation (rejects 0-triangle or truncated files), transforms OpenSCAD right-handed Z-up millimeters into Godot right-handed Y-up meters via `(x, y, z)_mm -> (x/1000, z/1000, -y/1000)_m` (`det = +1`, preserving outward CCW winding), offsets local vertices around each subassembly's declared mechanical `pivot_mm` (storing node `translation` in meters), recomputes unit face normals, and writes a spec-compliant multi-node glTF 2.0 `.glb`.
   - `scad_pipeline.py`: compiles all 8 standardized articulated parts (`frame`, `belt`, `potty_gate`, `waste_drawer`, `wash_bar`, `odor_fan`, `safety_guard`, `dog_proxy`) per machine, checks floor contact (`|min_z| <= 2.5 mm`) and bounding-box parity against `profile.json` (`±35 mm`), packs `godot/assets/models/d01..d06.glb`, and renders `renders/d01..d06.png`.

3. **Godot 4.7.2 Interactive Simulator (`godot/`):**
   - `catalog_loader.gd`: loads `res://data/catalog.json` and imports `.glb` scenes directly at runtime via `GLTFDocument.append_from_file()` + `generate_scene()`. Cross-script references use explicit `preload("res://scripts/...")` so a fresh clone with zero `.godot/` cache boots and passes headless verification cleanly.
   - `cycle_controller.gd`: deterministic phase state machine (`IDLE`, `WALK`, `POTTY_PAUSE`, `WASTE_CAPTURE`, `WASH_AND_DRY`, `ODOR_PURGE`, `FAULT_STOP`), the KEST1, KSAFE1 and KWALK1 relay states, and simulated odor-index dynamics. The catalog tells it what each machine’s wiring needs: `restart_dwell_s`, `manual_reset`, `clear_deck_reset` and `walk_key`.
   - `machine_rig.gd`: binds all 8 named subassembly nodes from each `.glb`, animates mechanical joints around their OpenSCAD pivots, renders the green/red dog-clearance wireframe, and handles exploded/X-ray cutaway modes.
   - `airflow_visualizer.gd`, `camera_rig.gd`, `hud_controller.gd`, `main.gd`: studio lighting, airflow/odor streamline visualization, orbital camera, engineering HUD, and 2×3 Showroom layout.
   - `headless_verify.gd` & `capture_views.gd`: automated headless assertions and `xvfb-run` Mesa OpenGL screenshot verification.

## 2. Fault traces and Godot playback

[`safety_hil.py`](../src/dog_machines/safety_hil.py) produces the 36-scenario (`HIL-01`–`HIL-36`) [simulation ledger](../machines/safety-hil-report.json), timing diagrams (`D01`, `D02`, `D03`, `D04`, `D06`) and [verification guide](SAFETY_HIL_VERIFICATION.md). For D06, [`d06_hil.py`](../src/dog_machines/d06_hil.py) checks the commercial netlist against its blueprint and runs twelve fault cases (`HIL-18`–`HIL-24`, `HIL-30`, and `HIL-33`–`HIL-36`). All residential (`HIL-01`–`HIL-17`, `HIL-25`–`HIL-29`, and `HIL-31`–`HIL-32`) and commercial (`HIL-18`–`HIL-24`, `HIL-30`, and `HIL-33`–`HIL-36`) scenarios evaluate at 1 ms resolution (with documented 1 s lumped thermal/stack steps on `HIL-08` and `HIL-16`) and retain exact event-transition samples on both sides of switching edges.

Every plant uses one relay model, `SafetyRelay` in [`safety_relay.py`](../src/dog_machines/safety_relay.py). [`hil_sweep.py`](../src/dog_machines/hil_sweep.py) checks when the D01–D04 relays [open and close again](SAFETY_HIL_VERIFICATION.md#when-a-relay-closes-again) on 3,066 base input timings per machine, plus 56 for the D02 walk key, 2,598 for the D03 E-stop, and 118 `kcmd_weld` single-weld restart-inhibit timings across D01–D04 (`15,002` total cases). The hold length comes from `RESTART_DWELL_MS` in [`safety_wiring.py`](../src/dog_machines/safety_wiring.py), which also sets the netlist text, the `CTP-01` limit and the simulator’s `restart_dwell_s`.

[`safety_hil.py`](../src/dog_machines/safety_hil.py) (`residential_step_keys` and `residential_playback_markers`, re-exported by [`home_fit.py`](../src/dog_machines/home_fit.py)) applies the same discrete `step_keys` staircase holding (`occupied`, `cross_fault`, `wash_w`, `mist_w`, `actuator_w`, `led1_on`, `status_short`, `kcmd1_edm`, `kcmd2_edm`, binary `{0, 24}` `dom_act_v`) and strictly monotonic in-bounds **Pause at an event** markers to all 24 residential scenarios as `d06_hil.py` provides for `HIL-18`–`HIL-24`, `HIL-30`, and `HIL-33`–`HIL-36`. [`home_fit.py`](../src/dog_machines/home_fit.py) validates the report before exporting all 36 traces into `godot/data/catalog.json`. [`hil_console_panel.gd`](../godot/scripts/hil_console_panel.gd) holds discrete values until their next sample, interpolates continuous channels, renders gold event tick marks, and drives synchronized 3D playback (D03 fold, D01 drum snapback, D04 `LOUV1` damper, D06 shutter overlay attached to the wash bar without altering OpenSCAD geometry). [headless_verify.gd](../godot/scripts/headless_verify.gd) checks all 36 scenarios, step edges, and live 3D kinematic pose updates on event jumps.

To refresh the agent-run simulation and catalog together, run the following commands from the project root.

```bash
PYTHONPATH=src python3 -m dog_machines.safety_hil --build
PYTHONPATH=src python3 -m dog_machines.home_fit
PYTHONPATH=src python3 -m dog_machines.safety_hil --check
PYTHONPATH=src python3 -m dog_machines.home_fit --check
```

## 3. Residential bench previews

[`cradle_fit.py`](../src/dog_machines/cradle_fit.py) reads the deployed belt from each D01–D05 GLB using this project's unindexed triangle format. It restores the pivot and converts vertices back to OpenSCAD millimeters. For each slat it cancels the shared edges of horizontal upper triangles, then fills alternating bands of the remaining outline to preserve drainage slots. The resulting rectangles must match the triangle area. Every slat on a belt must have the same local pattern before the preview can reuse it.

The projection clips each of the four 24-sided pad outlines against those rectangles. The highest slat with positive overlap sets the height of the level cradle. Each pad has a vertical gap and three areas in mm² for material at that height, material below it and openings. The side profile shows the smaller gap of each pair. A sliver of material can change the height abruptly. The [rig guide](CTP_BENCH_TEST_RIG.md#four-pad-footprints) describes the limits of this geometric model.

The [rig summary](../machines/ctp-test-rig-summary.json) stores the combined percentage at the cradle plane in `sweep_at_plane_pct` for steps 0 through 100. It also stores the individual pad results at steps 10, 50 and 90. [Unit tests](../tests/unit/test_pad_coverage.py) check the area totals and use an independent integral across D02’s slotted strips. CAD tests repeat the projections on fresh OpenSCAD exports and check all 24 vertices on each pad against the cradle mesh.

[`test_rig.py`](../src/dog_machines/test_rig.py) joins these positions to validated residential intake templates by machine and protocol ID. The report keeps the profile footprint screen, clamp fit, proof ballast margin and contact status separate. [`build_manual.py`](../src/dog_machines/build_manual.py) uses the same fixture assignments. With Wave 19's reinforced `75.0 kg` cradle, all five residential proof targets (`39.0`–`72.0 kg`, including `D04`'s `72.0 kg` target with `+3.0 kg` margin) clear the modeled deadweight limit while remaining unmeasured on hardware. The intake grader checks reported metrics independently of kit selection.

[`home_fit.py`](../src/dog_machines/home_fit.py) validates the rig summary before exporting the catalog. At each slider position, [`pad_coverage.gd`](../godot/scripts/pad_coverage.gd) computes the intersections directly with Godot’s `Geometry2D.intersect_polygons`. The pad maps, [3D cradle](../godot/scripts/test_rig_viewer.gd) and [side profile](../godot/scripts/cradle_profile.gd) share the resulting pose. The host stays deployed and assembled. The other fixtures stay beside the host.

[Headless verification](../godot/scripts/headless_verify.gd) drives all 505 slider positions and compares Godot’s combined percentages with Python’s to within 0.001 percentage points. At the 15 presets it also compares each pad’s gap and three areas. The slider never interpolates between presets.

### CTP-02 opening comparison

[`opening_fit.py`](../src/dog_machines/opening_fit.py) takes the spaces between successive slat tops as horizontal gaps. It recovers internal slots by finding the uncovered intervals in each band of the common slat pattern. Adjacent intervals with identical endpoints form one rectangular slot. Edge cutouts and stepped openings cause validation to stop because the rectangular comparison cannot represent them.

The [bench rig](CTP_BENCH_TEST_RIG.md#ctp-02-opening-comparison) stores the slot rectangles once per deck, with separate totals for gaps and slots by blade. Each centered tip has its thickness along X and its 18 mm span along Y. The comparison rounds dimensions to 0.001 mm before checking both axes. The smaller difference determines whether the outline clears both edges, touches an edge or overlaps material. A [CAD test](../tests/cad/test_ctp_test_rig.py) checks each tip against the exported gauge.

[`opening_map.gd`](../godot/scripts/opening_map.gd) constructs the openings in deck coordinates from the catalog. The map selects the nearest center of the chosen type. The 3D locator uses the higher adjacent top and converts CAD coordinates to Godot meters. The [detail view](../godot/scripts/opening_detail.gd) draws the blade and opening at the same scale. The viewer hides the cradle and excludes it from ray picking until the selection clears. Headless tests compare the three outcome counts for each blade, deck and opening type with Python. The plan comparison only checks outlines. Bench measurements stay separate.

### Stepped gauge approach

[`gauge_approach.py`](../src/dog_machines/gauge_approach.py) models a vertical approach with the three blades on a common flat back. The selected tip is centered across the width of the opening. Along its length, **Center tip** aligns the selected tip with the opening center and **Center row** aligns the midpoint of the outer tips. The [CAD test](../tests/cad/test_ctp_test_rig.py) compares the position and size of all three end faces with a fresh OpenSCAD export.

The reference height is the higher of the adjacent slat tops for a gap and the surrounding slat top for a slot. For each slat rectangle that touches or overlaps a tip in plan, the selected blade’s height at that encounter equals `slat height − reference height + touching blade length − selected blade length`. The largest nonnegative height determines the first encounter on the way down. All blades tied at that height count. An empty list of touching blades distinguishes an unobstructed approach to the plane from a touch at zero height.

The [rig summary](../machines/ctp-test-rig-summary.json) groups equal outcomes by deck, opening type, selected blade and alignment. [`gauge_approach.gd`](../godot/scripts/gauge_approach.gd) computes the stop from the individual slat rectangles. The slider moves the existing gauge mesh as one rigid body from 24 mm above the reference to that stop. A longer blade can extend below the reference plane over an opening. The default approach only considers the upper faces. D02 also offers the slot depth view below.

Headless verification checks the grouped outcomes across 1,074 approaches and the world positions of the three tip centers. It also checks the slider, the isolated belt view and the return to the original fixture layout.

### D02 slot depth

[The slot sweep](../src/dog_machines/slot_depth.py) reads the deployed D02 belt and frame triangles in CAD millimeters. A downward-facing horizontal surface shared by every slat sets the underside limit. Some end slats merge with the rollers, so only part of that plane needs to be exposed. The simulation stops when the selected tip reaches the underside or any tip touches a surface, whichever comes first.

For each blade, the sweep clips nearby triangles to its closed rectangular footprint. Interpolating Z at each cut preserves sloping roller facets and partial crossbar overlaps. The highest remaining vertex gives the first surface under that blade, including edge contact. The selected tip’s depth at that instant is `slat top − surface height + selected blade length − touching blade length`. The smallest depth wins. Ties retain all contacts. A negative depth places the selected tip above the opening.

The [generated summary](CTP_BENCH_TEST_RIG.md#d02-slot-depth) uses one index per slot into a table of distinct profiles. Each profile holds both alignments and all three selections. The map and slider use the same entry. The [section shader](../godot/scripts/slot_section.gdshader) clips the rendered belt and frame to a local slice behind the gauge back. This display setting leaves the collision geometry intact. The simulation excludes the handle, guards, other assemblies, tilt, movement of the belt and material deformation.

[Dimensional tests](../tests/unit/test_slot_depth.py) independently evaluate the 24-sided roller profiles and crossbar extents. The [CAD test](../tests/cad/test_scad_d01_d03.py) reruns the sweep on a fresh export. Godot checks the transformed tip centers for all 522 choices, the map controls and the restoration of assembly materials.

### D02 gauge and side guards

[The guard check](../src/dog_machines/guard_check.py) recovers the integral rod from the terminal extrusion of the gauge GLB. The rod spans 148–210 mm along the printed handle. Its round side and flat print spine together project to a 62 × 12 mm rectangle in the deployed plan. The 12 mm width matters at the front edge of the side guard.

The model uses the selected blade length and the rod’s offset from the shoulder to bound all possible rod heights. It includes the starting pose and extends to the underside limit even where the blade tips would stop earlier. Within that band and the sampled X range, the frame and guard triangles form vertical, axis-aligned surfaces. The check rejects a change in section, slices each triangle at mid-height and pairs the resulting boundaries into rectangles. The same plan therefore applies throughout the vertical travel. The viewer holds the gauge at the start so a side overlap is visible before any blade descends.

For each slot, the selected blade stays centered across X. Reversing the gauge changes the signs of both the offset of the flat back in X and the rod’s extension in Y. The comparison includes shared edges. The [rig summary](CTP_BENCH_TEST_RIG.md#d02-guard-check) records the affected slot numbers separately for the guard and post. The map counts a slot once even if both parts overlap.

[Godot](../godot/scripts/guard_check.gd) intersects the projected rectangles independently and compares the results with the recorded slot lists in headless verification. The [unit tests](../tests/unit/test_guard_check.py) use the CAD dimensions and center distances. A [fresh D02 export](../tests/cad/test_scad_d01_d03.py) and [fresh gauge export](../tests/cad/test_ctp_test_rig.py) also reproduce the report. The poses are independent. The model does not simulate turning a tool through nearby parts, assess the grip or grade the roller-apron requirement.

### Residential CTP zones, Wave 19 CAD remediation & fixture fits

[The zone-fit analyzer](../src/dog_machines/zone_fit.py) reads the stationary `belt`, `frame`, `wash_bar`, `potty_gate`, `safety_guard`, and `odor_fan` meshes from `godot/assets/models/d01..d05.glb`, fixture geometry from `ctp_test_rig.glb`, and compiled 2D DXF plate contours from `fabrication/d01..d05/*.dxf` (cross-checked against 3D GLB plenum faces). It computes three read-only reports embedded in [the rig summary](CTP_BENCH_TEST_RIG.md) and `godot/data/catalog.json`:

- **Deck-end roller aprons (`roller_aprons`):** Slices the `Y = 0` centerline plane into exact 2D `(X, Z)` cross-section segments (merged along collinear boundary edges) at both deck ends against the integral `Ø12 mm` probe rod, measuring entry openings, 2D corner distances, exact signed circle-to-polygon roller and moving rigid-slat corner (`R_corner`) clearances (using unfiltered closed cross-section ray casting), hood seam gaps, and outer vertical skirt continuity. Following Wave 19 remediation, all 10 residential deck ends (`D01`–`D05` rear and front) report `0.0 mm` solid overlap, `+12.50..+14.00 mm` bare-roller clearance, `+1.71..+2.71 mm` moving-slat corner clearance, and above-slat anti-pinch entry openings (`4.70`–`6.50 mm < 12.0 mm`) blocking the `Ø12 mm` probe in static CAD.
- **Stationary rear relief grates (`relief_grate`):** Cancels shared interior edges on the rear grate top plane of `D01`, `D03`, `D04`, and `D05` to recover exact 3D slot rectangles, thickness (`3.0 mm` matching compiled DXFs), closed `potty_gate` rotary drum core/flange clearances, and plenum edge intrusion (`0.0 mm` across all four machines; `present: false` on `D02`).
- **Remaining fixture fits (`fixture_fits`):** Evaluates the upgraded `76 mm`-tall, `40 mm` open-throat side-entry `sto_drop_timer_mount` C-clamp across `D01`–`D05`, the slim `44 mm` open-front `pedal_abuse_load_adapter` against `D05`'s outboard treadle (`11.0 mm` cheek clearance), `-Y` birch cheek, and crank arm (`+3.0 mm` pin clearance), and the `236 mm`-aperture / `260 mm`-flange `smoke_tracer_plenum_shroud` against each machine's plenum port, rear bulkhead/frame cutouts, splash guards (`0.0 mm` overlap), and `D04`'s `LOUV1` turret.

[`zone_fit_diagram.gd`](../godot/scripts/zone_fit_diagram.gd) renders native 2D cross-section and plan diagrams inside `Test Rig (T)`, while [test_zone_fit.py](../tests/unit/test_zone_fit.py) and fresh OpenSCAD exports in [test_scad_d01_d03.py](../tests/cad/test_scad_d01_d03.py) / [test_scad_d04_d06.py](../tests/cad/test_scad_d04_d06.py) enforce fail-closed parity.

### Rebuild

After updating 2D plate sources under `cad/dxf/`, regenerate the compiled DXFs first via `PYTHONPATH=src python3 -m dog_machines.dxf_packs --build` (and `PYTHONPATH=src python3 -m dog_machines.sheet_nesting --build` if plate bounds changed) before refreshing the test rig and catalog. After updating tracked machine meshes or residential intake templates, refresh the dependent files from the repository root (`test_rig --check` verifies all embedded `zone_fit` sub-reports).

```bash
PYTHONPATH=src python3 -m dog_machines.test_rig --build
PYTHONPATH=src python3 -m dog_machines.build_manual --build
PYTHONPATH=src python3 -m dog_machines.home_fit
PYTHONPATH=src python3 -m dog_machines.test_rig --check
```
