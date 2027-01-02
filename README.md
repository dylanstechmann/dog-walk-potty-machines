# Dog Walk & Potty Machines (`D01`–`D06`)

Six parametric indoor dog walk, odor-controlled potty, and washdown machine concept studies modeled in **OpenSCAD** and explored interactively in **Godot 4.7.2**—inspired by the multi-concept engineering comparison structure of [`diaper-changing-machines`](https://github.com/dylanstechmann/diaper-changing-machines).

> **Honest Status Boundary:** This is a personal hobby and learning project developed with assistance from AI tools. All OpenSCAD assemblies, Home-Fit/odor scorecards, and Godot 4.7.2 simulations are **agent-run concept studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`). None of these machines have been fabricated, physically safety-tested, or evaluated with live dogs.

![Godot 4.7.2 Interactive 6-Machine Showroom](renders/godot_showroom.png)

## Six Machine Concepts (`D01`–`D06`)

| ID | Concept | Track / Tier | Doorway (`<= 760 mm`) | Footprint (`L × W × H`) | Overhead Moving Mass | Odor Control | Dog Sizes | OpenSCAD Source | Preview |
|---|---|---|---|---|---:|---|---|---|---|
| **D01** | Rear Potty-Dock Slat-Mill | Track 1 / **Tier A** | PASS (`700 mm`) | `1520 × 700 × 960 mm` (`1.06 m²`) | `0.00 kg` | High (`45 CFM`, rotary seal + twist bagger) | Small, Medium, Large | [`d01_rear_dock_mill.scad`](cad/machines/d01_rear_dock_mill.scad) | [PNG](renders/d01.png) |
| **D02** | Under-Deck Washdown Belt *(Home Flagship)* | Track 1 / **Tier B** (`96.9 kg`, over the `80 kg` limit) | PASS (`720 mm`) | `1380 × 720 × 920 mm` (`0.99 m²`) | `0.00 kg` | High (`55 CFM`, under-deck scraper + carbon sump) | Small, Medium, Large | [`d02_underdeck_washdown.scad`](cad/machines/d02_underdeck_washdown.scad) | [PNG](renders/d02.png) |
| **D03** | Wall-Mount Fold-Away Station | Track 1 / **Tier A** | PASS (`660 mm`) | `1280 × 660 × 1280 mm` (`0.84 m²`) | `0.00 kg` | High (`40 CFM`, wall-cabinet scrubber + drawer) | Small, Medium *(Large out of envelope)* | [`d03_wallmount_foldaway.scad`](cad/machines/d03_wallmount_foldaway.scad) | [PNG](renders/d03.png) |
| **D04** | Enclosed Carbon-Pod Booth | Track 1 / **Tier B** | PASS (`750 mm`) | `1560 × 750 × 1280 mm` (`1.17 m²`) | `1.15 kg` | High (`80 CFM`, HEPA + `2.5 kg` carbon turret) | Small, Medium, Large | [`d04_carbon_pod_booth.scad`](cad/machines/d04_carbon_pod_booth.scad) | [PNG](renders/d04.png) |
| **D05** | Zero-Electronics Passive Gravity-Slat Unit | Track 2 (`0 W`) / **Tier A** | PASS (`680 mm`) | `1480 × 680 × 900 mm` (`1.01 m²`) | `0.00 kg` | Medium (`0 CFM`, foot-pedal rotary trapdoor + charcoal bin) | Small, Medium, Large | [`d05_passive_gravity_slat.scad`](cad/machines/d05_passive_gravity_slat.scad) | [PNG](renders/d05.png) |
| **D06** | Commercial Multi-Dog Washdown Tunnel | Commercial / **Tier C** | FAIL (`940 mm`) | `2100 × 940 × 1340 mm` (`1.97 m²`) | `4.20 kg` | High (`120 CFM`, plumbed hot flush + macerator) | Small, Medium, Large (`<= 65 kg`) | [`d06_commercial_tunnel.scad`](cad/machines/d06_commercial_tunnel.scad) | [PNG](renders/d06.png) |

See the full published gate rules and side-by-side comparison in [`docs/HOME_FIT.md`](docs/HOME_FIT.md), technical pipeline details in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), canine mechanical safety & odor-control notes in [`docs/SAFETY_AND_ODOR_DESIGN.md`](docs/SAFETY_AND_ODOR_DESIGN.md), zero-software hardware safety schematics & sub-BOMs in [`docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md`](docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md), all five residential (`D01`–`D05`) 2D CNC/laser DXF packs in [`docs/D02_D05_ENGINEERING_PACKS.md`](docs/D02_D05_ENGINEERING_PACKS.md), closed-form bench-prototype packages in [`docs/D01_BENCH_PROTOTYPE.md`](docs/D01_BENCH_PROTOTYPE.md), [`docs/D02_BENCH_PROTOTYPE.md`](docs/D02_BENCH_PROTOTYPE.md), [`docs/D03_BENCH_PROTOTYPE.md`](docs/D03_BENCH_PROTOTYPE.md), [`docs/D04_BENCH_PROTOTYPE.md`](docs/D04_BENCH_PROTOTYPE.md) & [`docs/D05_BENCH_PROTOTYPE.md`](docs/D05_BENCH_PROTOTYPE.md), the zero-live-dog qualification kit in [`docs/CTP_BENCH_TEST_RIG.md`](docs/CTP_BENCH_TEST_RIG.md), and the `36`-scenario `1 ms` safety HIL verifier in [`docs/SAFETY_HIL_VERIFICATION.md`](docs/SAFETY_HIL_VERIFICATION.md).

## Engineering Packs, Safety Schematics & Sub-BOMs (Wave 2)

- **Reconciled Hardware Sub-BOMs (`D01`–`D06`):** `machines/d01..d06/sub-bom.json` reconciles all CAD-modeled part groups (`fabricated_structural`, `printable_petg_pom`, `cots_hardware_and_drive`, `soft_contact_and_consumables`) to within `0.05 kg` of the weight in `profile.json`, paired with explicit `cad_modeled: false` fastener/bearing/seal schedules and assembly sequences.
- **Zero-Software Hardware Safety Schematics & FMEAs (`D01`–`D06`):** `machines/d01..d06/safety-wiring.json` + vector diagrams in [`docs/schematics/`](docs/schematics/d02_safety_schematic.svg) document dual-channel Hardware-STO occupancy cutoffs and `40 °C` mechanical thermal fuses (`D01`–`D04`, `D06`) contrasted against `D05`'s `0 W` deck-weight mechanical pedal latch (`CTP-01`–`CTP-06` all `unmeasured`).
- **Parametric OpenSCAD 2D CNC/Laser DXF Packs (`D02` & `D05`):** `13` tracked 2D DXF plates compiled from [`cad/dxf/d02_plates.scad`](cad/dxf/d02_plates.scad) and [`cad/dxf/d05_plates.scad`](cad/dxf/d05_plates.scad) under `fabrication/d02/` and `fabrication/d05/`, verified for bounding-box parity and previewed in [`docs/dxf_previews/d02_plates_sheet.svg`](docs/dxf_previews/d02_plates_sheet.svg) and [`docs/dxf_previews/d05_plates_sheet.svg`](docs/dxf_previews/d05_plates_sheet.svg) (`manufacturing_release: false`).

| `D02` Flagship Safety Schematic (24 V STO) | `D05` Zero-Electronics Schematic (`0 W`) |
|---|---|
| ![D02 Safety Schematic](docs/schematics/d02_safety_schematic.svg) | ![D05 Safety Schematic](docs/schematics/d05_safety_schematic.svg) |

| `D02` 2D CNC/Laser DXF Cut Sheet (7 Plates) | `D05` 2D CNC/Laser DXF Cut Sheet (6 Plates) |
|---|---|
| ![D02 DXF Sheet](docs/dxf_previews/d02_plates_sheet.svg) | ![D05 DXF Sheet](docs/dxf_previews/d05_plates_sheet.svg) |

## Bench-Prototype Packs (`D02`, `D05`) & `CTP-01`–`CTP-06` Test Rig (Wave 3)

- **Closed-Form Bench-Prototype Packages (`D02` & `D05`):** [`docs/D02_BENCH_PROTOTYPE.md`](docs/D02_BENCH_PROTOTYPE.md) and [`docs/D05_BENCH_PROTOTYPE.md`](docs/D05_BENCH_PROTOTYPE.md) (generated from `machines/{d02,d05}/bench-prototype-pack.json`) add `12` worst-case & 3-sigma RSS 1D tolerance stack-ups (`TS-D02-01..06`, `TS-D05-01..06`), `45 kg` dynamic `2g` canine trot slat-bending screening (explicitly rejecting unsupported full-width slats in favor of twin under-belt glide rails), drum-shaft & ISO 281 bearing $L_{10h}$ life, tip-stability thresholds, fastener joint stress/torque schedules + machine-readable cut/fastener CSVs (`fabrication/{d02,d05}/*_cut_and_fastener_schedule.csv`), and active carbon breakthrough (`D02`) vs. `0 W` copper eddy-brake thermal & POM-C latch lockout (`D05`) analyses.
- **Parametric OpenSCAD `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit:** [`cad/test_rig/ctp_test_rig.scad`](cad/test_rig/ctp_test_rig.scad) models `6` zero-live-dog bench qualification fixtures (reinforced cruciform-rib ballast cradle up to `75.0 kg`, stepped `3.0/3.5/4.0 mm` paw-pinch go/no-go gauge, `76 mm`-tall `40 mm` open-throat side-entry STO drop-timer C-clamp, `D05` slim `44 mm` open-front `150 N` foot-pedal abuse load adapter, `500 mL` splash-funnel + thermocouple stand, and `236 mm`-aperture / `260 mm`-flange anemometer/smoke-tracer plenum shroud), packed into [`godot/assets/models/ctp_test_rig.glb`](godot/assets/models/ctp_test_rig.glb) and screened for residential deck fit in [`docs/CTP_BENCH_TEST_RIG.md`](docs/CTP_BENCH_TEST_RIG.md).

![CTP-01..06 OpenSCAD Bench Qualification Test-Rig Kit](renders/ctp_test_rig.png)

## Rev B CAD/DXF Closures, Printable STL Pack & Bench Intake CLI (Wave 5)

- **`D02` & `D05` Rev B CAD/DXF Redline Closures:** Closed all 6 Wave 3 `cad_to_prototype_redlines` directly in [`d02_underdeck_washdown.scad`](cad/machines/d02_underdeck_washdown.scad), [`d05_passive_gravity_slat.scad`](cad/machines/d05_passive_gravity_slat.scad), [`d02_plates.scad`](cad/dxf/d02_plates.scad), and [`d05_plates.scad`](cad/dxf/d05_plates.scad)—adding twin under-belt glide rails (`186.7 mm` / `180 mm` spans), `D02`'s under-deck forward suction baffle, exact `1118.0 mm` 2D/3D drum-bore spacing & `80 mm` drawer height, plus `D05`'s keyed `Ø90 mm` stop collar (`Z = 152 mm`), `Ø42 mm` flanged steel H7 sleeve bores, reinforced `16 mm` POM-C latch neck, outboard foot treadle, and ventilated slotted flywheel shroud (all inside `<= 680 mm` doorway width).
- **8-Part Desktop-FDM 3D-Printable STL Pack:** [`cad/printables/d02_d05_printables.scad`](cad/printables/d02_d05_printables.scad) compiles 8 single-connected-body, `Z = 0` seated prototype parts (`fabrication/printables/*.stl`, `8,860` triangles, `0` degenerate triangles, all `<= 250 × 210 × 210 mm`), verified in [`docs/PRINTABLE_STL_PACK.md`](docs/PRINTABLE_STL_PACK.md).
- **Fail-Closed `CTP-01`–`CTP-06` Bench-Measurement Intake & Grading CLI:** [`bench_intake.py`](src/dog_machines/bench_intake.py) generates blank unmeasured templates ([`bench_logs/d02_ctp_template.json`](bench_logs/d02_ctp_template.json), [`bench_logs/d05_ctp_template.json`](bench_logs/d05_ctp_template.json)) pinned to `safety-wiring.json` & `bench-prototype-pack.json` thresholds and strictly grades filled bench logs (`--grade`, exit codes `0` = PASS, `2` = FAIL, `3` = INCOMPLETE) while never authorizing live-animal use ([`docs/BENCH_MEASUREMENT_INTAKE.md`](docs/BENCH_MEASUREMENT_INTAKE.md)).

![Desktop-FDM 8-Part Printable STL Kit (D02 & D05)](renders/printable_stls_kit.png)

## Step-by-Step Build & Wiring Manuals, Shop Checklists & Rev C Closures (Wave 6)

- **`D02` Automated Flagship Build & Wiring Harness Manual:** [`docs/D02_BUILD_AND_WIRING_MANUAL.md`](docs/D02_BUILD_AND_WIRING_MANUAL.md) & [`machines/d02/build-manual.json`](machines/d02/build-manual.json) specify `4` DIN terminal strips (`TB1`–`TB4`), `84` point-to-point wires (`W-D02-01`–`W-D02-84`, enforcing dual-channel `OCC1 -> KEST1 -> WKEY1 -> KSAFE1` and `PAW1 -> KEST1` loops, separate `TB4:5`/`TB4:6` `TFUSE1` isolation, `ampacity >= 1.25×` load and `>=` branch fuse, and an `MCU1` that can read the safety relays but not switch them), `6` pre-power multimeter safety gates, and an `8`-stage assembly sequence synced to exact `FJ-D02-01..05` torques and `TS-D02-01..06` checks.
- **`D05` Zero-Electronics Build & Mechanical Rigging Manual (`0 W`):** [`docs/D05_BUILD_AND_WIRING_MANUAL.md`](docs/D05_BUILD_AND_WIRING_MANUAL.md) & [`machines/d05/build-manual.json`](machines/d05/build-manual.json) enforce `0` electrical wires, document `8` mechanical linkages (`LK-D05-01`–`LK-D05-08`) covering the `4× 25 N` deck-weight springs, keyed `Ø90 mm` stop-collar lockout (`150 N` pedal abuse), and `2.0 mm` eddy-brake air gap, plus a `7`-stage assembly guide synced to `FJ-D05-01..05` torques.
- **Printable Unmanned `CTP-01`–`CTP-06` Shop Checklists:** [`docs/D02_SHOP_CHECKLIST.md`](docs/D02_SHOP_CHECKLIST.md) and [`docs/D05_SHOP_CHECKLIST.md`](docs/D05_SHOP_CHECKLIST.md) pair OpenSCAD bench-rig fixtures, calibrated instrument lists, and `bench_logs/{d02,d05}_ctp_template.json` thresholds with deterministic `bench_intake --grade` runbooks (`hardware_status: unmeasured`, zero live dogs).
- **Rev C CAD/DXF/STL & Tooling Refinements:** Aligned `D02`'s `80 mm` waste drawer datum (`Z = 36..116 mm`) to `d02_side_chassis_plate.dxf` (`Y = -64` / `Z = 34..118 mm`) and lowered the 3D sump pan to `Z = 24..34 mm` with belt-clear `560 mm` rail crossbars, added `D05`'s belt-clear `Z = 174 mm` transverse rail tie-bars + front `Z = 180..198 mm` riser pedestals + matching `r = 4` latch corner on both CNC DXF and 14 mm FDM STL, eliminated the single degenerate STL triangle across all 8 printables (`degenerate_triangle_count == 0`), and accelerated `bench_intake --check` to `< 1 s`.

| `D02` Point-to-Point Harness & Terminal Map | `D05` `0 W` Mechanical Linkage & Stop-Collar Map |
|---|---|
| ![D02 Harness Diagram](docs/manuals/d02_harness_diagram.svg) | ![D05 Linkage Diagram](docs/manuals/d05_linkage_diagram.svg) |

## Interactive Build Guide, Printable Kit, CNC Stock Nesting & Safety HIL (Wave 7)

- **CNC Stock Sheet Nesting & Material Utilization (`sheet_nesting.py`):** [`docs/D02_D05_STOCK_NESTING.md`](docs/D02_D05_STOCK_NESTING.md) & `machines/{d02,d05}/sheet-nesting.json` pack all `13` verified `D02` (`74` part instances across `8` sheets, including the full loop of `65×` `14 mm` POM-C drainage slats on three `1220 × 610 mm` sheets) and `D05` (`8` instances across `6` sheets) DXF plates with explicit `2.0 mm` laser/waterjet and `6.35 mm` CNC router kerf clearances, `12.0 mm` edge margins, and real DXF-contour vector cut sheets in [`docs/nesting/`](docs/nesting/d02_stock_nesting.svg).
- **Deterministic `1 ms` Safety-State & Fault-Injection HIL Verifier (`safety_hil.py`):** [`docs/SAFETY_HIL_VERIFICATION.md`](docs/SAFETY_HIL_VERIFICATION.md) & [`machines/safety-hil-report.json`](machines/safety-hil-report.json) execute `8` deterministic `1 ms`-tick fault-injection scenarios (`HIL-01`–`HIL-08`) tracing `1:1` to `FMEA-D02-01..05`, dual-channel `KSAFE1` welded-contact cross-fault lockout (`HIL-06`), and `FMEA-D05-01..04` (`0 W` mechanical lockout & vented copper eddy-brake thermal ceiling), proving non-safety `MCU1` can never bypass `KSAFE1`/`TFUSE1` (`simulation_only: true`, `hardware_status: unmeasured`).
- **Interactive Godot 4.7.2 Build Guide (`B`) & 8-Part Printable Kit Viewer (`P`):** All `8` desktop-FDM binary STLs are packed into a multi-node PBR platter [`godot/assets/models/printable_stls_kit.glb`](godot/assets/models/printable_stls_kit.glb), and `godot/data/catalog.json` embeds both `D02` (`8`-stage) & `D05` (`7`-stage) build manuals and printable profiles for progressive 3D assembly walkthroughs (`Prev [` / `Next ]`, auto-X-ray chassis for under-deck stages, cyan active highlights, translucent upcoming ghosts) and clickable `250 × 210 × 210 mm` FDM envelope inspection.

| `D02` Interactive Build Guide (`Stage 3/8`, Key `B`) | 8-Part Desktop-FDM Printable Kit (`Key P`) |
|---|---|
| ![D02 Build Guide](renders/godot_d02_build_guide.png) | ![Desktop-FDM Printable Kit](renders/godot_printable_kit.png) |

| `D02` Stock Sheet Cut Nesting (`8` Sheets, `74` Parts) | `D05` Stock Sheet Cut Nesting (`6` Sheets, `8` Parts) |
|---|---|
| ![D02 Stock Nesting](docs/nesting/d02_stock_nesting.svg) | ![D05 Stock Nesting](docs/nesting/d05_stock_nesting.svg) |

![D02 Deterministic 1 ms Safety HIL Fault-Injection Waveforms](docs/manuals/d02_hil_timing_diagram.svg)

## Compact Apartment Champion `D03` Full Engineering Pack & Interactive Fold-Away Simulation (Wave 8)

- **`D03` 2D CNC/Laser DXF Pack & Stock Sheet Nesting (`21` Tracked DXFs Across `D02`, `D03` & `D05`):** [`cad/dxf/d03_plates.scad`](cad/dxf/d03_plates.scad) adds `8` closed-loop CNC/laser plates (`d03_wall_cabinet_side_panel`, `16 in` / `406.4 mm` stud-slotted `d03_french_cleat_wall_bar`, `726 × 72 mm` `d03_fold_deck_side_rail`, `d03_belt_side_plate`, `d03_dock_tray`, `d03_relief_grate_compact`, `d03_carbon_tower_baffle`, and `d03_splash_pane_and_wing`), nested across `5` standard stock sheets in [`docs/nesting/d03_stock_nesting.svg`](docs/nesting/d03_stock_nesting.svg) and previewed in [`docs/dxf_previews/d03_plates_sheet.svg`](docs/dxf_previews/d03_plates_sheet.svg).
- **`D03` Closed-Form Bench Pack, `CTP` Intake Template & `12`-Part FDM Kit:** [`docs/D03_BENCH_PROTOTYPE.md`](docs/D03_BENCH_PROTOTYPE.md) & [`machines/d03/bench-prototype-pack.json`](machines/d03/bench-prototype-pack.json) (unified `cad_revision: "rev_c"` across `D02`/`D03`/`D05`) compute `7` WC/RSS tolerance stack-ups (`TS-D03-01..07`), `16 in` wood-stud French-cleat pullout margins (`8× M8×75` lag bolts, `7.5×` SF), twin `300 N` pull-type lift-spring fold kinematics (`<= 45 deg/s`), `26 kg` `2g` compact slat bending, `40 CFM` vertical carbon tower EBCT (`0.154 s`), and `192 W` SELV power budget (`139 W` peak). [`bench_logs/d03_ctp_template.json`](bench_logs/d03_ctp_template.json) adds unmanned `CTP-01`–`CTP-06` intake grading, and [`cad/printables/d03_printables.scad`](cad/printables/d03_printables.scad) adds `4` `D03` single-body `Z = 0` desktop-FDM STLs (`12` total across `D02`/`D03`/`D05`, `15,008` triangles, `0` degenerate triangles) packed into the `3 × 4` multi-node [`godot/assets/models/printable_stls_kit.glb`](godot/assets/models/printable_stls_kit.glb).
- **`D03` 60-Wire Build & Wiring Manual + `11`-Scenario Safety HIL (`HIL-01`–`HIL-11`):** [`docs/D03_BUILD_AND_WIRING_MANUAL.md`](docs/D03_BUILD_AND_WIRING_MANUAL.md), [`docs/manuals/d03_harness_diagram.svg`](docs/manuals/d03_harness_diagram.svg), and [`docs/D03_SHOP_CHECKLIST.md`](docs/D03_SHOP_CHECKLIST.md) specify `60` point-to-point wires (`W-D03-01`–`W-D03-60`) across `4` DIN strips (`TB1`–`TB4`) enforcing dual-channel `OCC1 -> KEST1 -> STOW1 -> KSAFE1` and `PAW1 -> KEST1` loops, isolated `TB4:3/4` `40 °C` `TFUSE1 -> MIST_V`, and an `MCU1` that can read the safety relays but not switch them. [`safety_hil.py`](src/dog_machines/safety_hil.py) expands to `11/11` deterministic `1 ms` fault-injection scenarios (`ALL_11_SIMULATED_PASS`), adding `HIL-09` (`D03` `OCC1`), `HIL-10` (`STOW1` + `STRUT1` damped fold rate), `HIL-11` (`TFUSE1` on `MIST_V`), and [`docs/manuals/d03_hil_timing_diagram.svg`](docs/manuals/d03_hil_timing_diagram.svg).
- **Godot 4.7.2 Interactive `D03` Fold-Away Deck (`Key F`), `D03` Build Guide (`B`) & `12`-Part Print Kit (`P`):** Splitting `D03`'s hinged `726 mm` walking deck cleanly at its `Ø12 mm` pivot shaft (`X = -58, Z = 152 mm`, `28 mm` from rail rear edge matching `d03_fold_deck_side_rail.dxf`) with outboard kinematic `STRUT1` lift springs (`|Y| = 320 mm`) enables live **`Fold / Stow Deck (F)`** folding (`+88°` upright, `280 mm` upper cabinet depth / `642 mm` folded deck face / `757 mm` over rigid front legs vs `1280 mm` deployed, swing-in splash wings + live `STOW1` Hardware-STO lockout cutting actuators to `0 W` while keeping `24 W` odor blower active), `D03 (7)` progressive Build Guide stepping, and `12`-part `3 × 4` Printable Kit inspection.

| `D03` Fold-Away Stowed (`+88°`, `Key F`) & `STOW1` STO | `D03` Interactive Build Guide (`Stage 2/7`, Key `B`) |
|---|---|
| ![D03 Folded](renders/godot_d03_folded.png) | ![D03 Build Guide](renders/godot_d03_build_guide.png) |

| `D03` 60-Wire Harness & Wall-Cleat Diagram | `D03` Stock Sheet Cut Nesting (`5` Sheets, `13` Parts) |
|---|---|
| ![D03 Harness Diagram](docs/manuals/d03_harness_diagram.svg) | ![D03 Stock Nesting](docs/nesting/d03_stock_nesting.svg) |

![D03 Wall-Mount Fold-Away 1 ms Safety HIL Waveforms](docs/manuals/d03_hil_timing_diagram.svg)

## Complete Tier A Lineup (`D01` Full Pack) & Interactive Safety HIL Console (Wave 9)

- **All `4/4` Tier A Champions Complete (`D01`, `D02`, `D03`, `D05`; `D02` moved to Tier B in Wave 27) — `D01` Rev C CAD, `29` DXFs & Stock Sheet Nesting:** Upgraded [`d01_rear_dock_mill.scad`](cad/machines/d01_rear_dock_mill.scad) to Rev C with twin curved under-slat POM-C glide rails, transverse tie-bars, and front riser pedestals (rebuilt [`godot/assets/models/d01.glb`](godot/assets/models/d01.glb) and [`renders/d01.png`](renders/d01.png)). Added `8` closed-loop CNC/laser plates in [`cad/dxf/d01_plates.scad`](cad/dxf/d01_plates.scad) (`29` tracked DXFs across `D01`/`D02`/`D03`/`D05`), previewed in [`docs/dxf_previews/d01_plates_sheet.svg`](docs/dxf_previews/d01_plates_sheet.svg) and nested across `6` standard stock sheets (`52` part instances, including all `42×` `12 mm` Baltic birch walking slats on one `1525 × 1525 mm` sheet) in [`docs/nesting/d01_stock_nesting.svg`](docs/nesting/d01_stock_nesting.svg).
- **`D01` Closed-Form Bench Pack, `CTP` Intake & `16`-Part `4 × 4` FDM Kit:** [`docs/D01_BENCH_PROTOTYPE.md`](docs/D01_BENCH_PROTOTYPE.md) & [`machines/d01/bench-prototype-pack.json`](machines/d01/bench-prototype-pack.json) (unified `cad_revision: "rev_c"` across all `4` Tier A packs) verify `6` WC/RSS tolerance stack-ups (`TS-D01-01..06`), `45 kg` `2g` birch slat bending (`4.11×` SF supported vs `0.82×` rejected `560 mm` span), `45 CFM` rear carbon plenum (`0.306 m/s`, `0.142 s` EBCT), torsion-spring rotary seal return (`0.35 s`), passive magnetic coast brake (`0.28 s`), and `240 W` IEC Class II SELV power budget (`183 W` peak). [`bench_logs/d01_ctp_template.json`](bench_logs/d01_ctp_template.json) adds unmanned `CTP-01`–`CTP-06` intake grading, and [`cad/printables/d01_printables.scad`](cad/printables/d01_printables.scad) adds `4` `D01` single-body `Z = 0` desktop-FDM STLs (`16` total across `D01`/`D02`/`D03`/`D05`, `20,416` triangles, `0` degenerate triangles) packed into the `4 × 4` multi-node PBR platter [`godot/assets/models/printable_stls_kit.glb`](godot/assets/models/printable_stls_kit.glb).
- **`D01` `56`-Wire Build & Wiring Manual + `14/14` Safety HIL (`HIL-01`–`HIL-14`):** [`docs/D01_BUILD_AND_WIRING_MANUAL.md`](docs/D01_BUILD_AND_WIRING_MANUAL.md), [`docs/manuals/d01_harness_diagram.svg`](docs/manuals/d01_harness_diagram.svg), and [`docs/D01_SHOP_CHECKLIST.md`](docs/D01_SHOP_CHECKLIST.md) specify `56` point-to-point wires (`W-D01-01`–`W-D01-56`) across `4` DIN strips (`TB1`–`TB4`) enforcing dual-channel `OCC1 -> KEST1 -> KSAFE1` and `PAW1 -> KEST1` loops, isolated `TB4:3/4` `40 °C` `TFUSE1 -> WASH_V`, `6` pre-power safety gates, `7` assembly stages, and an `MCU1` that can read the safety relays but not switch them. [`safety_hil.py`](src/dog_machines/safety_hil.py) expands to `14/14` deterministic `1 ms` scenarios (`ALL_14_SIMULATED_PASS`), adding `HIL-12` (`D01` `OCC1 -> KSAFE1`), `HIL-13` (`D01` AC power loss torsion-spring rotary drum close `90° -> 0°` in `0.35 s` + passive magnetic brake), `HIL-14` (`D01` `TFUSE1` on `WASH_V`), [`docs/manuals/d01_hil_timing_diagram.svg`](docs/manuals/d01_hil_timing_diagram.svg), and downsampled live `trace_samples` across all `14` scenarios.
- **Godot 4.7.2 Interactive Safety HIL Waveform & Fault-Injection Console (`Key H`), `4/4` Tier A Build Guides (`B`) & `16`-Part Print Kit (`P`):** New [`hil_console_panel.gd`](godot/scripts/hil_console_panel.gd) renders a live native `_draw()` multi-channel oscilloscope in the right HUD with dashed limit thresholds, crimson fault-onset line, scrubbable/playable `HIL-01`–`HIL-14` cursor (`Space`, `[` / `]`), synchronized 3D machine switching & fault-orange subsystem highlighting, and live mechanical playback (`0° -> +88°` `D03` damped fold in `HIL-10` and `90° -> 0°` spring-closed rotary drum in `HIL-13`). Build Guide now supports all `4/4` Tier A champions (`D01 (7)`, `D02 (8)`, `D03 (7)`, `D05 (7)`), Print Kit displays all `16` parts on a `4 × 4` platter (`D01` violet-indigo, `D02` sky-cyan, `D03` emerald, `D05` amber), and Exploded View locks cleanly while `D03` is folded (`Key F`).

| Interactive Safety HIL Console (`HIL-10` Live Fold, Key `H`) | `D01` Interactive Build Guide (`Stage 3/7`, Key `B`) |
|---|---|
| ![Godot Safety HIL Console](renders/godot_hil_console.png) | ![D01 Build Guide](renders/godot_d01_build_guide.png) |

| `D01` `56`-Wire Harness & Spring-Drum Diagram | `D01` Stock Sheet Cut Nesting (`6` Sheets, `52` Parts) |
|---|---|
| ![D01 Harness Diagram](docs/manuals/d01_harness_diagram.svg) | ![D01 Stock Nesting](docs/nesting/d01_stock_nesting.svg) |

![D01 Rear Potty-Dock 1 ms Safety HIL Waveforms](docs/manuals/d01_hil_timing_diagram.svg)

## Complete 5/5 Residential Lineup (`D04` Acoustic/HEPA Carbon-Pod Booth) & Live `LOUV1` HIL (Wave 10)

- **All `5/5` Residential Home Concepts Complete (`D01`–`D05`) — `D04` Honest `Tier B` Rev C CAD, `37` DXFs & Stock Sheet Nesting:** Upgraded [`d04_carbon_pod_booth.scad`](cad/machines/d04_carbon_pod_booth.scad) to Rev C with twin curved under-slat POM-C glide rails (`193.3 mm` span), widened `620 mm` base plinth trough clearing the belt shrouds, front riser pedestals, and aligned `80 mm` waste drawer (`Z = 34..114 mm`), preserving `D04`'s honest **`Tier B Conditional Home`** rating (`119.8 kg > 80 kg`, `1.15 kg > 0.75 kg` overhead louver/impeller). Added `8` closed-loop CNC/laser plates in [`cad/dxf/d04_plates.scad`](cad/dxf/d04_plates.scad) (`37` tracked DXFs across `D01`–`D05`, incl. `440 × 760 mm` `d04_interior_splash_liner` and `Ø224 mm` `d04_rooftop_turret_baffle`), previewed in [`docs/dxf_previews/d04_plates_sheet.svg`](docs/dxf_previews/d04_plates_sheet.svg) and nested across `7` standard stock sheets (`54` part instances, including all `43×` `12 mm` Baltic birch continuous-loop slats on one `1525 × 1525 mm` sheet) in [`docs/nesting/d04_stock_nesting.svg`](docs/nesting/d04_stock_nesting.svg).
- **`D04` Acoustic/HEPA/Stack-Vent Bench Pack, `CTP` Intake & `20`-Part `4 × 5` FDM Kit:** [`docs/D04_BENCH_PROTOTYPE.md`](docs/D04_BENCH_PROTOTYPE.md) & [`machines/d04/bench-prototype-pack.json`](machines/d04/bench-prototype-pack.json) (unified `cad_revision: "rev_c"` across all `5/5` residential packs) verify `6` WC/RSS tolerance stack-ups (`TS-D04-01..06`), acoustic lining attenuation (`46 dBA` lined vs `60 dBA` rejected bare aluminum shell), `80 CFM` HEPA H13 + `2.5 kg` carbon radial static-pressure matching (`260 Pa` radial vs `65 Pa` rejected axial, `0.524 m/s` inward grate draw, `0.213 s` EBCT), fail-open `LOUV1` passive buoyancy stack ventilation (`164.5 ppm` CO₂ / `2.11 °C` steady rise via coupled `0.593 m²` open-portal + chimney flow with `7.2 W/K` insulated shell UA), `Ø68 mm` passive drum parity, `48 kg` `2g` birch slat bending (`3.72×` SF supported vs `0.74×` unsupported), and `288 W` IEC Class II SELV power budget (`219 W` peak). [`bench_logs/d04_ctp_template.json`](bench_logs/d04_ctp_template.json) adds unmanned `CTP-01`–`CTP-06` grading (`72.0 kg` proof load, `<= 0.40 s` `LOUV1` open), and [`cad/printables/d04_printables.scad`](cad/printables/d04_printables.scad) adds `4` `D04` single-body `Z = 0` desktop-FDM STLs (`20` total across `D01`–`D05`, `25,456` triangles, `0` degenerate triangles, `< 30 mm²` overhang on all support-free parts) packed onto a `225 mm`-pitch `4 × 5` PBR platter [`godot/assets/models/printable_stls_kit.glb`](godot/assets/models/printable_stls_kit.glb).
- **`D04` `54`-Wire Build & Wiring Manual + `17/17` Safety HIL (`HIL-01`–`HIL-17`):** [`docs/D04_BUILD_AND_WIRING_MANUAL.md`](docs/D04_BUILD_AND_WIRING_MANUAL.md), [`docs/manuals/d04_harness_diagram.svg`](docs/manuals/d04_harness_diagram.svg), and [`docs/D04_SHOP_CHECKLIST.md`](docs/D04_SHOP_CHECKLIST.md) specify `54` point-to-point wires (`W-D04-01`–`W-D04-54`) across `4` DIN strips (`TB1`–`TB4`) enforcing dual-channel `OCC1 -> KEST1 -> KSAFE1` and `PORT1 -> KEST1` loops, disjoint `TB4:3`/`TB4:4` `40 °C` `TFUSE1 -> WASH_V`, `4` linkages incl. `LK-D04-01` `LOUV1` fail-open spring, `6` pre-power safety gates, `7` stages, and an `MCU1` that can read the safety relays but not switch them. [`safety_hil.py`](src/dog_machines/safety_hil.py) expands to `17/17` deterministic `1 ms` scenarios (`ALL_17_SIMULATED_PASS`), adding `HIL-15` (`D04` `OCC1 -> KSAFE1`), `HIL-16` (`D04` AC & `80 CFM` turret loss: `LOUV1` opens `10° -> 85°` in `0.201 s`, coupled open-portal + `LOUV1` stack holds `156.4 ppm` CO₂ & `2.08 °C` rise over `60 s`, rotary drum seals in `0.232 s`), `HIL-17` (`D04` `TFUSE1 <= 40.0 °C` on `WASH_V`), and [`docs/manuals/d04_hil_timing_diagram.svg`](docs/manuals/d04_hil_timing_diagram.svg).
- **Godot 4.7.2 `5/5` Residential Build Guides (`B`), `17`-Scenario HIL Console + Live Rooftop `LOUV1` Damper (`H`) & `20`-Part `4 × 5` Print Kit (`P`):** `machine_rig.gd` mounts twin procedural rooftop `LOUV1` fail-open butterfly damper blades on `D04` that open smoothly `10° -> +85°` both during live `Power Loss` / `Odor Fan Off` fault injection AND during `HIL-16` oscilloscope playback (`hil_console_panel.gd` now draws dark pill backgrounds behind dashed limit labels). Build Guide expands to all `5/5` residential machines (`D01 (7)`, `D02 (8)`, `D03 (7)`, `D04 (7)`, `D05 (7)`), Print Kit displays all `20` parts on a `4 × 5` platter (`D04` rose-magenta), and `capture_views.gd` renders `14` `1280 × 720` showcase views.

| `D04` Safety HIL Console (`HIL-16` Rooftop `LOUV1` `+85°`, Key `H`) | `D04` Interactive Build Guide (`Stage 5/7` HEPA+Carbon Turret, Key `B`) |
|---|---|
| ![D04 HIL LOUV1 Console](renders/godot_d04_hil_louver.png) | ![D04 Build Guide](renders/godot_d04_build_guide.png) |

| `D04` `54`-Wire Harness & Fail-Open `LOUV1` Diagram | `D04` Stock Sheet Cut Nesting (`7` Sheets, `54` Parts) |
|---|---|
| ![D04 Harness Diagram](docs/manuals/d04_harness_diagram.svg) | ![D04 Stock Nesting](docs/nesting/d04_stock_nesting.svg) |

![D04 Enclosed Carbon-Pod Booth 1 ms Safety HIL Waveforms](docs/manuals/d04_hil_timing_diagram.svg)

## D06 commercial tunnel fault playback (Wave 11)

Press **6** then **H** to inspect the commercial tunnel. The console now covers all six concepts. Use **Browse by machine** to switch concepts without leaving playback. Pick a case and use **Pause at an event** to compare the inputs, electrical cutoff and mechanical response.

| Case | Simulated fault | What to look for |
|---|---|---|
| HIL-18 | Occupancy with the wash command stuck on | The pad trips while the macerator and rinse supplies are energized. Both drop out while the fan stays on. |
| HIL-19 | Conveyor pull cord | The conveyor drive stays off after the cord is released. |
| HIL-20 | Mains loss | The fan and hood lose power together. The shutter continues moving. |
| HIL-21 | Heater short | The thermal cutoff isolates the rinse and hood branch while the upstream relay stays closed. |
| HIL-22 | Entry light curtain | The curtain alone trips the relay while both floor pads are clear. |
| HIL-23 | Pull cord with the conveyor command stuck on | Releasing the cord and pressing reset leaves the conveyor off until its command goes off and on again. |
| HIL-24 | Walk key pulled with a dog on the conveyor | The conveyor stops. Putting the key back leaves it off while the command is still on. |

In **HIL-22**, select **Relay open** at `34 ms`, **Shutter halfway** at `94 ms` and **Shutter closed** at `154 ms`. The fault starts at `20 ms`. The blue strip indicates hood power and the teal blades show the assumed `120 ms` shutter travel. The [simulated waveforms and assumptions](docs/SAFETY_HIL_VERIFICATION.md#reading-the-commercial-tunnel-traces) describe the distinction between the relay target and shutter travel.

![D06 HIL-22 at 94 ms with hood power off and the shutter halfway closed](renders/godot_d06_hil_shutter.png)

D06 remains a Tier C commercial concept. These agent-run simulations provide no physical qualification, UV exposure assessment or authorization for operation. Hardware remains unmeasured.

## Residential bench rig and cradle placement (Wave 12)

Press **T** on D01–D05 to see the empty cradle on the deployed deck. Choose **Rear**, **Center** or **Front** to compare the 3D position with the slat profile. Select a protocol to see its intake limits and highlight the assigned fixtures. **Kit** shows all six loose fixtures and is the default on D06, which has no residential intake template.

| D03 compact deck, front placement | D04 booth, CTP-06 proof target (upgraded 75.0 kg cradle) |
|---|---|
| ![D03 front placement with a 10.09 mm projected rear gap](renders/godot_d03_ctp_profile.png) | ![D04 empty cradle clearing the 72.0 kg proof target with +3.0 kg margin](renders/godot_d04_ctp_limit.png) |

Two findings from the agent-run [cradle comparison](docs/CTP_BENCH_TEST_RIG.md) matter when reading the previews.

- **D03** has a 1,000 mm usable profile and a 530.3 mm upper slat span. Moving a level cradle from the rear to the front changes the projected rear pad gap from 4.25 to 10.09 mm.
- **D04** originally surfaced a `-4.5 kg` shortfall against the Wave 12 `67.5 kg` cradle; Wave 19 reinforced the cradle with cruciform load-transfer ribs, an `18 mm` ballast deck, and a `178 mm` Olympic barbell post (`250 mm` overall cradle height; `75.0 kg` modeled limit), clearing D04's `72.0 kg` target with **`+3.0 kg` margin** while keeping all hardware unmeasured.

## Four-pad coverage on the residential decks (Wave 13)

On D02, all four pads show a **0.00 mm gap** at center, yet **46.34%** of their combined footprint lies over drainage slots and spaces between slats. The remaining **53.66%** lies over material at the height of the empty cradle.

![D02 at center with four pad maps, the slat profile and the empty cradle](renders/godot_ctp_test_rig.png)

Press **2** then **T** to try this view. Drag **Travel** or use `[` and `]` to move in 1% steps. **Rear**, **Center** and **Front** jump to 10%, 50% and 90%. Each map shows the share of one pad at the cradle plane in teal. Amber marks lower material and gray marks openings. The totals beneath the maps combine all four pads.

For a different example, choose **D03** and **Front**. The rear pads sit 10.09 mm above the nearest slats. Across the four pads, 18.61% of the area is at the cradle plane, 73.09% is over lower slats and 8.30% is over openings. The [rig guide](docs/CTP_BENCH_TEST_RIG.md#four-pad-footprints) compares all five decks.

The side view exaggerates height. Even a sliver of a higher slat can set the height of the entire rigid, level cradle. These agent-run projections leave physical contact, stability and load distribution unverified. All [bench logs](bench_logs/) are blank.

## CTP-02 opening inspector (Wave 14)

On D02, the **4 × 18 mm** blade outline overlaps both edges of a **3.0 mm** gap between slats. The same outline sits entirely inside each of the **87 drainage slots** cut into those slats. Each slot measures **14.7 × 123.2 mm** in the model. The slat gap limit alone leaves those slots unassessed.

| D02 drainage slot | D02 gap between adjacent slats |
|---|---|
| [![Blade outline inside the central drainage slot](renders/godot_d02_ctp_slot.png)](renders/godot_d02_ctp_slot.png) | [![Edges of the blade outline overlapping two slats](renders/godot_d02_ctp_gap.png)](renders/godot_d02_ctp_gap.png) |

Press **2** then **T** and choose **CTP-02**. Switch between **Slots** and **Gaps**, click the deck map or step with `[` and `]`. The gold marker follows the selected opening. Choose a blade thickness to compare its teal outline with the gold edges in the enlarged plan. Red marks overlap. Press **Esc** to restore the cradle.

None of the 92 modeled gaps between slats on D01–D05 is wider than its intake limit. The 13 on D03 are 3.1 mm wide, against a limit of 3.5 mm. The rest are exactly at theirs. The [agent-run comparison](docs/CTP_BENCH_TEST_RIG.md#ctp-02-opening-comparison) keeps the height changes on curved decks separate from the horizontal widths. Physical probe access, blade rejection and roller coverage remain unverified.

## Stepped gauge approach (Wave 15)

The 4 mm blade fits inside a D02 slot in plan view. What happens when all three blades move together? With the 4 mm tip centered on the slot, the longer 3 mm blade touches a slat first. The selected tip is still **12 mm above the opening**. Shifting the row by **46 mm** puts all three tips over the slot and lets the selected tip reach the upper plane.

| Center tip | Center row |
|---|---|
| [![Long blade touching the slat with the 4 mm tip 12 mm above the opening](renders/godot_d02_gauge_tip.png)](renders/godot_d02_gauge_tip.png) | [![All three blades over the same D02 slot with the 4 mm tip at the plane](renders/godot_d02_gauge_row.png)](renders/godot_d02_gauge_row.png) |

Press **2** then **T** and choose **CTP-02**. Leave **Slots** and **4.0 mm** selected. Compare **Center tip** and **Center row**, then drag **Lower gauge** to replay the approach. Teal marks the selected blade and red marks first contact. **Plan** restores the full machine.

The [agent-run comparison](docs/CTP_BENCH_TEST_RIG.md#stepped-gauge-approach) covers both alignments at 179 openings on D01–D05. The model stops on the first touch, including edge contact, or when the selected tip reaches the reference plane. Physical insertion, access around other components and rejection of the gauge remain unverified.

## D02 slot depth (Wave 16)

The 87 drainage slots have identical outlines. What sits beneath them changes how far the gauge can descend. With the row centered and the **4 mm** tip selected, the longer **3 mm** blade touches a roller under six slots and a frame crossbar under six more. The selected tip stops **5.194 mm** below the slat top at the front roller, **6.253 mm** at the rear roller, and **6 mm** over either crossbar. In the other 75 slots, the selected tip reaches the **14 mm** underside limit without any tip touching the belt or frame.

| Slot 86 · front roller | Slot 5 · frame crossbar | Slot 44 · underside limit |
|---|---|---|
| [![Long tip touching the front roller](renders/godot_d02_depth_roller.png)](renders/godot_d02_depth_roller.png) | [![Long tip touching the frame crossbar](renders/godot_d02_depth_frame.png)](renders/godot_d02_depth_frame.png) | [![Selected tip at the dashed underside line](renders/godot_d02_depth_limit.png)](renders/godot_d02_depth_limit.png) |

Press **2** then **T**, choose **CTP-02**, and open **Slot depth** from **Plan**. Click **Roller**, **Frame**, or **Limit** to jump to the next matching slot. Drag **Lower gauge** to replay the movement. The end view reports the selected tip’s depth. The inspector identifies the blade that touches first and the depth of that surface.

The [agent-run sweep](docs/CTP_BENCH_TEST_RIG.md#d02-slot-depth) covers all three blade selections and both alignments on the stationary OpenSCAD model. The calculation checks rigid tip faces against the belt and frame. This view omits the grip, guards, belt motion and tolerances. Physical probe access remains unverified.

## D02 gauge and side guards (Wave 17)

At slot 27, the selected blade is still **24 mm above the deck** when the rod at the end of the handle intersects both the side guard and a frame post. Turn the gauge around the same opening and the rod points back over the deck.

| Slot 27 · rod toward +Y | Slot 27 · rod toward −Y |
|---|---|
| [![Rod crossing the blue guard and violet frame post](renders/godot_d02_guard_post.png)](renders/godot_d02_guard_post.png) | [![Reversed gauge with the rod pointing over the belt](renders/godot_d02_guard_flip.png)](renders/godot_d02_guard_flip.png) |

Press **2** then **T** and select **CTP-02 → Guard check → Find overlap**. Use **Flip rod** to compare directions. The map marks affected slots in red. **Center row** shifts the gauge along the same slot.

The [agent-run check](docs/CTP_BENCH_TEST_RIG.md#d02-guard-check) found **57 overlaps in 1,044 placements** across 87 slots, three blade selections, two alignments and two directions. All 57 involved the 3 mm tip centered on an outer slot. The two orientations differ at the front of the deck. At [slot 85](renders/godot_d02_guard_edge.png), the reversed rod misses the end of the guard by 5.5 mm along X.

Only the integral rod, side guards and frame posts enter this comparison. Grip clearance, hand access and the physical roller-apron test remain unverified.

## Residential CTP zones, CAD remediation & HIL event parity (Waves 18–19)

Wave 18 extended read-only static CAD qualification across all five residential assemblies (`D01`–`D05`) and unified discrete step-hold + **Pause at an event** playback across all 22 Safety HIL scenarios (`HIL-01`–`HIL-22`). Wave 19 physically remediated the surfaced OpenSCAD machine and `CTP` bench-rig fixture interferences and 3D-vs-2D mismatches while keeping all hardware unmeasured:

| D02 remediated front roller apron (0.0 mm overlap) | D01 rear relief grate (1:1 DXF match & 0.0 mm plenum overlap) |
|---|---|
| [![D02 above-slat front roller apron hood clearing moving slat corners by +2.08 mm and blocking the Ø12 mm probe](renders/godot_d02_ctp_apron.png)](renders/godot_d02_ctp_apron.png) | [![D01 rear relief grate 1:1 3D-vs-DXF match with 0.0 mm plenum overlap](renders/godot_d01_ctp_grate.png)](renders/godot_d01_ctp_grate.png) |

| D05 slim open-front pedal adapter (0.0 mm overlap) | HIL-10 D03 residential event jumps & step hold |
|---|---|
| [![D05 slim 44 mm open-front pedal adapter clearing -Y birch cheek and crank arm](renders/godot_d05_ctp_fixtures.png)](renders/godot_d05_ctp_fixtures.png) | [![HIL-10 D03 Pause at an event jump to Fold halfway](renders/godot_d03_hil_events.png)](renders/godot_d03_hil_events.png) |

- **Deck-end roller aprons (`CTP-02 → Aprons`):** Exact `Y = 0` 2D cross-section checks across all 10 residential deck ends (`D01`–`D05` rear & front) now verify **0.0 mm** solid roller overlap (eliminating `D02`'s `6.0 mm` front overlap), positive bare-roller clearances (`+12.50..+18.00 mm`), positive moving rigid-slat corner sweep clearances (`+1.71..+7.42 mm` outside `R_corner = hypot(r + slat_t/2, slat_w/2)`), closed outer skirts, and above-slat anti-pinch entry openings (`4.36`–`6.49 mm < 12.0 mm`) blocking the `Ø12.0 mm` probe rod across all 10/10 ends (including `D05`'s newly covered front end and `D03`'s `0`–`88°` fold-safe rear hood).
- **Stationary rear relief grates, splash-guard DXFs & housings (`CTP-02 → Grate`):** All four stationary rear grates (`D01`, `D03`, `D04`, `D05`) now match their `3.0 mm` 304 stainless DXF plates with `0.000 mm` width, span, and thickness deltas and `0.0 mm` carbon-plenum overlap (eliminating `D01`'s `5.0 mm` plenum intrusion). Rear splash guards on `D01`, `D02`, and `D05` now seat cleanly on their side rails/cheeks clearing plenum/chimney housings, rear stanchions, and `D05`'s wash bar/foot pedal (`0.0 mm` overlap; `D05` deployed width exact `680.0 mm`) with matching 2D polycarbonate DXFs (`342 × 600 mm` on `D01`, `1136 × 600 mm` stepped fitting on a single `2440 × 1220 mm` sheet on `D02`, and `348 × 590 mm` on `D05`), `D02`'s rear bulkhead opens a `382 × 262 mm` window around the carbon plenum port, and `D05`'s rear frame wall opens a `284 × 324 mm` bay exposing the flush `280 × 320 mm` `-X` chimney face.
- **Upgraded `CTP` bench-rig fixtures (`Timer clamp`, `Pedal adapter`, `Tracer shroud`, `Cradle`):**
  - `occupancy_dummy_ballast_cradle` reinforced to **`75.0 kg`** modeled static proof capacity (`420 × 360 × 250 mm`, preserving exact 4-pad coverage across `D01`–`D05` while clearing `D04`'s `72.0 kg` target with `+3.0 kg` margin).
  - `sto_drop_timer_mount` redesigned as a compact **`76 mm`-tall, `40 mm` open-throat side-entry C-clamp** with captive M5 ears and side pinch-screw bores, fitting `D01` (`30 mm`), `D02` (`28 mm`), `D03` (`28/32 mm` on `92 mm` leg span), `D04` (`38 mm` front walk-in portal jamb wall, `880 mm` clear height), and `D05` (`32 mm`) laterally with **zero end-threading**.
  - `pedal_abuse_load_adapter` slimmed to a **`44 mm` open-front U-cradle** (`8 mm` walls, `28 mm` pocket, open `-X` crank-arm throat, raised `Z = 44 mm` `Ø10 mm` locking pin) paired with `D05`'s `11.0 mm` outboard treadle clearance (`0.0 mm` cheek overlap flush and centered; `+3.0 mm` pin clearance above crank arm).
  - `smoke_tracer_plenum_shroud` widened to a **`236 × 236 mm` clear inner aperture on a `260 × 260 mm` flange**, clearing all five ports (`D01` `+56 mm`, `D02` `+48 mm`, `D03` `+32 mm`, `D04` `Ø224 mm` `+12 mm` with LOUV1 hinge pins unpinned for seating, and `D05` `Ø90 mm` `+146 mm` on its flush `-X` exterior face) with **`0.0 mm` flange overhang** across `D01`–`D05`. See the [agent-run bench rig summary](docs/CTP_BENCH_TEST_RIG.md).
- **Residential HIL playback parity (`HIL-01`–`HIL-17`):** Every residential and commercial fault scenario (`22/22`) exposes discrete `step_keys` staircase holding for switched electrical/digital channels and monotonic **Pause at an event** jump markers with gold top/bottom oscilloscope ticks.

All Wave 18–19 checks evaluate static CAD solids and deterministic 1 ms plant simulations only (`simulation_only: true`, `hardware_status: "unmeasured"`, `physical_operation_authorized: false`, `manufacturing_release: false`).

## D02 compound-fault simulation (Wave 21)

Run the optional D02 [timing sweep](src/dog_machines/d02_hil_sweep.py) to check 2,610 combinations of a welded occupancy contact, a one-tick occupancy bounce, an apron/E-stop pulse, and a brief loss of mains. The model holds wash and belt commands on throughout. Cases exercise whether the actuator rail drops on time, whether wash and scraper power stay off and the belt brakes without restarting after isolation, and whether the cross-fault latch holds through power restoration and occupancy release.

```bash
PYTHONPATH=src python3 -m dog_machines.d02_hil_sweep --sweep
PYTHONPATH=src python3 -m dog_machines.d02_hil_sweep --replay 1899
```

Both commands print JSON. A failing sweep includes the first failing `case_id`, the input schedule, and the first failed check, and exits with status `2`. Pass that ID to `--replay` for all 90 one-millisecond samples. Case `1899` shows a welded contact with overlapping occupancy bounce, apron trip, and mains loss.

The agent-run sweep checks the existing D02 model on a fixed timing grid. PAW1 pulses last 1, 2, 14, or 25 ms and mains-loss pulses last 1 or 6 ms. Both vary in onset relative to the 20 ms occupancy edge. Hardware status remains `unmeasured`.

**Correction, added in Wave 22:** This sweep missed a hazard. The D02 relay re-closed on a single clear reading from the pad. In 38 of the 2,610 cases, that put 24 V back on the actuators for up to 14 ms with the dog on the deck. The sweep passed those cases because it expected the relay to re-close. It also never tried a bounce later than 2 ms after the dog steps on. The next section describes the fix.

## Restart hold on D01–D04 (Wave 22)

On the four powered home machines, the actuators now stay off until the deck has been clear for one full second. Before this wave, a 1 ms flicker in the deck pad could switch them back on with the dog still standing there.

| Dog on the deck from 20 to 60 ms, pad flickers at 34 ms | Wave 21 relay | Wave 22 relay |
|---|---|---|
| Actuators switch off | 33 ms | 33 ms |
| Back on under the dog | 34–47 ms | Never |
| Back on after the dog leaves | 60 ms | 1,059 ms |

All four machines give the same times. In this wave the [timing sweep](src/dog_machines/hil_sweep.py) grew to 2,986 cases on each of them. These include the Wave 21 list, a bounce at any point in the visit, a pad that chatters throughout, and a second visit or fault during the hold.

```bash
PYTHONPATH=src python3 -m dog_machines.hil_sweep --sweep
PYTHONPATH=src python3 -m dog_machines.hil_sweep --machine d03 --replay 2622
```

The first command takes under a minute. The second replays the case in the table. Its wash command stays on throughout, so since Wave 23 the actuators also stay off after the dog leaves. Replay case `2987` to see the 1,059 ms restart with the commands off. The Wave 21 commands and case IDs still work, and the D02 sweep now runs the longer list.

The Godot simulator holds capture and wash for the same second and shows **RESTART HOLD** while it waits. `CTP-01` gained two bench readings: how long the hold lasts, and whether the rail stays at 0 V while the ballast is rocked on and off the pad.

One second is an assumption. A dog that hops 0.30 m is off the pad for about half a second, and the hold allows twice that. A stock safety relay may need an added delay to meet it. For example, the [Pilz PNOZ s4](https://www.pilz.com/download/open/PNOZ_s4_Operat_Man_21396-EN-16.pdf) switches on within 300 ms in automatic start mode.

This wave left two design gaps, which the next section closes. Releasing the E-stop on D01, D02 and D04 let the machine restart one second later. The walking belts on D02 and D06 were fed through the relay that opens when a dog stands on the deck, so neither could walk a dog.

## E-stop reset and walk key (Wave 23)

Releasing the E-stop no longer restarts a machine, and both motor belts can now walk a dog.

| Machine | After an E-stop or a power cut | Walking belt |
|---|---|---|
| D01, D04 | Stays off until the reset button is pressed and let go | Moved by the dog |
| D02 | The same | Motor runs only with the walk key in |
| D03 | Had no E-stop yet. After a power cut it waited for the one-second hold | Moved by the dog |
| D06 | Needs the reset, then a second press once the tunnel is clear | Motor runs only with the walk key in |

- **Reset button.** The E-stop now has its own relay, which feeds the others. It closes only as the button is let go, so a jammed button resets nothing. Under IEC 60204-1, [resetting an emergency stop must not initiate a restart](https://www.idec.com/en-apac/solutions/safety/law/iso-iec/iec60204).
- **Walk key.** The key hangs on a cord clipped to the dog's harness. Pulling it out cuts the belt, as on [treadmills sold for dogs](https://sportypaws.co.uk/wp-content/uploads/2022/03/FFL-2021-owners-manual-A5-mono-FIN-25-08-2021.pdf). While it is in, the wash and the scraper have no power.
- **Neither one starts anything.** A relay that feeds a load cannot close while a command is on. A command that is stuck on therefore keeps the machine off after a reset.

The [wiring document](docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md#3-what-opens-and-closes-each-relay) lists what opens and closes each relay, and the four harness manuals carry the new wires. In this wave the sweep grew to 12,320 cases across D01–D04. These include an E-stop released with the reset pressed early, late or never, and a key pulled or returned around a walking dog. Four fault scenarios, `HIL-23` to `HIL-26`, cover the same faults on D02 and D06.

In the 3D simulator a trip ends the auto cycle on every machine, and nothing runs again until you ask for it. Machines with an E-stop also show **Reset (S)**. Pulling the walk key stops the belt until you ask for a walk again. D06 also stops for a reset each time a dog leaves the tunnel.

This wave left D03 without an E-stop. The next section adds one.

## E-stop on D03 (Wave 24)

D03 now has the same E-stop, reset button and relay as D01, D02 and D04. After a trip or a power cut, all five powered machines stay off until someone presses the reset button and lets it go.

- **Two kinds of stop on D03.** The E-stop button and the apron switch need the reset. The fold switch cuts the same motor and valve but needs no reset.
- **Lowering the deck starts nothing.** Until this wave, a wash cut off by folding the deck restarted one second after the deck came down in the 3D simulator. Folding now ends the cycle.
- **Missing command wires.** The rinse valves on D01–D04 and the scraper on D02 had no command wire in the harness manuals. Each motor and valve now has its own.

| Wires in the manual | D01 | D02 | D03 | D04 |
|---|---:|---:|---:|---:|
| Wave 23 | 35 | 49 | 26 | 35 |
| Wave 24 | 36 | 51 | 38 | 36 |

The manual check now has to account for every wire. A jumper across an E-stop contact, two circuits sharing a terminal, a swapped command or a wire that nothing calls for all fail it, whichever end of the wire is listed first.

The [timing sweep](src/dog_machines/hil_sweep.py) grew to 14,918 cases, and all of them pass. The 2,598 new ones repeat every earlier D03 interlock trip on the E-stop, then combine the E-stop with the fold switch. `HIL-27` releases the E-stop, then resets it with the mist command stuck on.

The [verification guide](docs/SAFETY_HIL_VERIFICATION.md#gaps-in-the-model) lists the gaps that remain. The main ones are that the control software has never run on a controller, that the relay sensing the commands is not safety-rated, and that nothing checks whether the walk key is clipped to the dog. Hardware remains unmeasured.

## Electrical parts lists (Wave 25)

Every part in a wiring diagram now has a row on that machine's parts list. Before this wave, 21 did not. The controller board was missing from all five powered machines, and the thermal cutoff from four. No list had a power cord, fuses or terminals.

| | D01 | D02 | D03 | D04 | D05 | D06 |
|---|---:|---:|---:|---:|---:|---:|
| Diagram parts missing before | 3 | 3 | 5 | 5 | 0 | 5 |
| Electrical rows now | 15 | 19 | 16 | 15 | 0 | 15 |

- **Ratings.** The [D01](docs/D01_BUILD_AND_WIRING_MANUAL.md#electrical-parts-to-buy), [D02](docs/D02_BUILD_AND_WIRING_MANUAL.md#electrical-parts-to-buy), [D03](docs/D03_BUILD_AND_WIRING_MANUAL.md#electrical-parts-to-buy) and [D04](docs/D04_BUILD_AND_WIRING_MANUAL.md#electrical-parts-to-buy) manuals start with a table of electrical parts and the rating each one needs. D06 has no wire harness yet, so its parts have no current ratings.
- **Checks.** If a current, fuse, contact or terminal changes in the harness, the checks fail until the parts list matches. They also fail if a diagram gains a part that nobody listed.
- **Before you buy.** Common relays and thermal cutoffs can fall short of what these machines need. The [buying notes](docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md#4-buying-the-electrical-parts) say what to look for.
- **D01 belt slats.** The list had 20 where the cutting file has 42. It now has 42, and the estimated weight is unchanged.
- **Cut-off table rows.** GitHub showed three rows in the D03 and D04 documents without their last cells, which hid the check on how fast D03's deck folds. They now show in full.

This wave also found parts that the safety analysis counts on but no diagram showed, and a brake on D02 with no wire. The next section adds both.

## Sensors and the belt brake (Wave 26)

The safety analysis counted on parts that no diagram showed. They are now drawn, listed and, on D01–D04, wired. A missing one fails the checks.

| Part | Machines | What it does |
|---|---|---|
| `TEMP1`, heater thermistor | D01–D04, D06 | Tells the controller when to switch the rinse heater off. Before this, only the 40 °C cutoff limited it |
| Fan speed signal | D01, D02 | Shows that the odor blower has stopped |
| `LED1`, fault light | D01 | Lights when the blower stops |
| `DP1`, filter switch | D02 | Shows that the carbon filter is clogged. It has to be set on the bench |

**D02's brake now has its own contacts.** It holds the belt still when it has no power. The harness said it shared the motor's supply, but listed no wire. That supply can stay up after a relay opens, because the motor stores charge, so the brake now has its own contact on both belt relays and its own fuse. It also grips whenever the belt command goes off.

The brake takes time to grip, which the design had left out. That makes D02's numbers worse:

| D02 | Before | Wave 26 | Limit |
|---|---:|---:|---:|
| Stop from wash speed (0.45 m/s) | 21.6 mm | 35.5 mm | 50 mm |
| Stop from a fast trot (1.8 m/s) | 251.4 mm | 307.2 mm | None of its own |
| Highest load on the 288 W supply | 225 W | 255 W | 288 W |
| Contacts `KSAFE1` needs | 3 | 4 | |

The bench test for the trot stop uses the estimate itself as its limit, so that limit rose too. Nothing independent says how far is safe.

The brake's 31 ms comes from one [8 N·m brake's datasheet](https://www.kendrion.com/fileadmin/user_upload/Downloads/Datasheets_Operating_instructions/Industrial_Brakes_INTORQ/operating-instructions-spring-applied-brake-BFK458.pdf), where it is an average for a 205 V coil. D02's coil is 24 V. The [buying notes](docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md#4-buying-the-electrical-parts) say how to wire it so it stays that quick, and why the fourth contact narrows the choice of relay.

| Wires in the manual | D01 | D02 | D03 | D04 |
|---|---:|---:|---:|---:|
| Wave 24 | 36 | 51 | 38 | 36 |
| Wave 26 | 42 | 60 | 40 | 38 |

The checks now also fail if the safety analysis names a part that its diagram lacks, if a harness drawing leaves out a wire, or if the belt is not slowing 31 ms after it loses power.

This wave also found that some belts could not close and that D03's rollers did not match its cutting plate. The next section fixes both.

## Belts that close and a deck that folds (Wave 27)

Most parts lists held only the slats on top of the deck, about half of what a belt needs. Every list now has a full loop. The slat counts, slat weights and roller positions come from [one table](src/dog_machines/belts.py), and the checks fail if a parts list, a cutting plate, a 3D model or a written slat count disagrees with it.

| | D01 | D02 | D03 | D04 | D05 | D06 |
|---|---:|---:|---:|---:|---:|---:|
| Slats before | 42 | 29 | 15 | 44 | 20 | 32 |
| Slats now | 42 | 65 | 34 | 43 | 42 | 64 |
| Estimated weight before | 68.5 kg | 72.0 kg | 48.0 kg | 92.0 kg | 52.0 kg | 165.0 kg |
| Estimated weight now | 74.1 kg | 96.9 kg | 60.5 kg | 119.8 kg | 56.6 kg | 197.6 kg |

- **D02 is now Tier B.** This wave brought it to 95.2 kg, over the 80 kg limit for Tier A. The longer belt adds about 10 kg. The other 13 kg was already in the drawings: the sump pan and splash guards weigh more than the parts list said.
- **D02 stops a little later.** The brake has more belt to stop, so a stop from wash speed takes 37.1 mm, up from 35.5 mm. The limit is 50 mm.
- **D01's front roller moved 10 mm**, because its 42 slats were too short for the loop.

**D03's deck could not fold as drawn.** Its rails ran into the fixed rails, nothing held the hinge shaft, and the rear roller sat where the shaft goes. Its gas struts were the pushing kind and sat above the deck, so they pressed it down. The new drawing has roller positions that match the cutting plate, fixed brackets for the shaft, rounded rail ends and two [gas springs that pull](https://www.bansbach.com/en/products/gas-springs/gas-traction-springs/gas-traction-spring-with-damping/). A test turns the deck from flat to folded, at slices across its whole width, and it touches nothing on the way.

| D03, simulated or calculated | |
|---|---:|
| Lift from the two springs, deck flat | 86.0 N·m |
| Weight of the deck, about its hinge | 75.2 N·m |
| Time to fold itself once unlatched | 9.9 s |
| Top speed while folding (limit 45°/s) | 35.3°/s |
| Most force needed to push it down again | 62 N |
| Wall bolts, times the calculated load | 7.4 |

Folded, D03 reaches 757 mm from the wall, not the 280 mm listed before. The 280 mm was only the cabinet. The potty dock and the upright deck stick out further.

The wall bolts had 11.6 times the calculated load before. They have less in hand because the check now puts the test load in the middle of the belt, further from the wall, and because the machine is heavier.

D03's splash wings still had to come off before the deck could fold, and nothing cushioned the deck where it stopped. The next section fixes both.

## Splash wings that swing in (Wave 28)

Each of D03's splash wings was one 740 mm sheet that crossed the deck's hinge and was held by six bolts. A slot now parts each sheet at the hinge. The rear pane stays put, and the front wing swings in behind the deck on a [piano hinge](https://www.pinet-industrie.com/en/products/1555-rolled-knuckle-continuous-hinge-40-mm-width), without tools.

Swing both wings in before you unlatch the deck, in either order, then stand clear while it folds. A wing that is still out stops the deck after 0.2°.

| D03, calculated | |
|---|---:|
| Most a wing bends when a 26 kg dog leans on it with 76 N | 7.7 mm |
| Most that lean pulls on the wing's 60 N magnet | 40 N |
| Squeeze of the rubber buffers as it lands (limit 6.5 mm) | 2.3 mm |
| The same at twice the speed, on one buffer | 6.2 mm |
| Gap between the folded deck and the wings, at worst | 7.4 mm |

- **What holds a wing.** Its front edge rests against a stop on the deck, at two heights. With only the lower one, the same lean would bend it 70 mm. Aluminium tubes along two edges stiffen the sheet. Without them it would bend 21 mm.
- **The deck lands on rubber.** Two [32 × 26 mm buffers](https://www.ganternorm.com/en/products/3.4-Installing-Lifting-Damping-with-Leveling-Feet-Lifting-Gear-and-Rubber-Buffers/Rubber-buffers/GN-254-Buffers-Stainless-steel-truncated-cone-shape-NBR-with-threaded-stud) stop it, on frames beside the cabinet.
- **The step to the potty dock is level.** Behind the deck's hinge was a groove 40 mm wide and up to 38 mm deep, right where the dog walks. A rubber flap with a steel strip under it now covers the groove, and bends up as the deck folds. The opening beside it, above the wash bar, is 12 mm wide instead of 24 mm.
- **D03 got 4.3 kg heavier.** That slowed the fold from 8.6 to 9.3 s and left the wall bolts 7.5 times their load instead of 7.7. Wave 30 added another 1.5 kg, and raised the springs' lower pins by 3 mm to carry it. The tables here and in the section before show the numbers since then.

The clash test now works out the angle of first contact for the deck and both wings. Before, it only looked every 2°. In the viewer, `F` swings the wings in and then folds the deck.

Nothing yet told the controller when to start a wash. The next section covers that.

## What starts a wash (Wave 29)

No document said what starts a wash, and the controller could not tell whether the deck was clear. D01–D04 now have [written rules](src/dog_machines/wash_controller.py) and the wires those rules need.

- **Only a visit starts a wash.** A dog has to spend 5 s on the deck, leave, and stay off it for 11 s. A reset, a power cut, a lowered deck or a repaired blower starts nothing.
- **D02's walking belt waits for its speed dial.** With the walk key in, the dial has to read zero before it can start the belt. A dial left turned up starts nothing.
- **A broken status wire only holds a load back.** One that shorts on can still start a wash. The list of gaps below says how.

| Once the deck is clear | First | Then |
|---|---|---|
| D01, D04 | Waste drum for 5 s | Warm rinse for 20 s |
| D02 | Belt and scraper for 12 s | Belt and warm rinse for 22 s |
| D03 | Waste drum for 5 s | Warm mist for 20 s |

D02 never scrapes and rinses at once. Together they would draw 307 W from its 288 W supply.

| Wires in the manual | D01 | D02 | D03 | D04 |
|---|---:|---:|---:|---:|
| Wave 28 | 42 | 60 | 40 | 38 |
| Wave 29 | 45 | 70 | 45 | 41 |

The new wires show the controller which safety relays are closed. It can read them but not switch them. D03 also reports whether its deck is down. D02 gains the speed dial, a speed signal for the belt motor, and a light that comes on when a stopped blower or a clogged filter makes it skip a wash.

The [wash sweep](src/dog_machines/wash_sweep.py) follows every order of dogs, E-stops, resets, walk key, dial, deck folds, power cuts, restarts and airflow faults, with any one status wire broken. It works out what should run from the events alone, and nothing else ran. Section 6 of each harness manual gives the rules in words.

This wave also fixed four older mistakes:

- **A check no machine could pass.** D02's manual asked for no connection at all between the controller and the relays, but they share a 24 V supply. The new check looks for a direct connection to the signal wires, and D01, D03 and D04 have it too.
- **A fault case that passed itself.** `HIL-05`, a stopped blower, set the flag it then checked. It now runs the wash rules, and also shows that a wash does start with a sound blower.
- **Pulsed enable signals.** D02's belt and the waste drums on D01, D03 and D04 were switched on by a pulsed signal. The relay that senses commands could miss one, so they are now steady.
- **The viewer's wash.** D02 no longer scrapes while it rinses, and its belt runs at 0.45 m/s in both steps. The viewer cuts the wait and the wash to a few seconds.

Wave 29 still left the deck switches to chance: a small dog could stand on the machine without opening one. The next section covers that.

## A deck that feels the whole dog (Wave 30)

D01–D04 rely on deck switches to know that a dog is there. Only D02's manual said where they go, one in each corner foot, and those feet carry the whole machine. A 5 kg dog hardly changes that load. Now the whole deck, belt and potty grate alike, rests on sprung switches and on nothing else.

![Top views of D01 to D04 before and after this wave, with the floor that rests on the deck switches in green and the wide openings in red](renders/deck_switches_before_after.png)

| | D01 | D02 | D03 | D04 |
|---|---:|---:|---:|---:|
| Deck switches | 8 | 4 | 8 | 8 |
| Anything on the deck heavier than this opens one | 4.0 kg | 3.6 kg | 4.0 kg | 4.0 kg |
| Weight before | 72.8 kg | 95.2 kg | 59.0 kg | 116.3 kg |
| Weight now | 74.1 kg | 96.9 kg | 60.5 kg | 119.8 kg |

- **Why no dog on the deck goes unseen.** Each switch opens at a set load on its corner, 0.4 to 0.9 kg more than the deck's own weight. All the settings on a machine add up to 4.0 kg at most, so a 5 kg dog has to open at least one, however it stands or lies.
- **No holes for a leg.** D04 had an opening about 100 mm long behind its grate and two more of 34 and 47 mm. D03 had one of 48 mm along each side of its grate, and D01 one of 32 mm. New trays and wider hoods close them. The widest openings left are the slots: 24 mm in the grates of D01 and D04, 16 mm in D03's, and 15 mm in D02's slats.
- **Grates that hold a paw.** Their 3 mm bars ran 412 to 502 mm with nothing under them, and one paw would have bent them for good. Ribs in the new trays now hold them up every 61 to 71 mm, enough for 1.2 to 1.4 times that load.
- **Belts that can sink.** The cutting files and manuals held each belt's rollers in the fixed side plates. Each belt now has its own pair of plates on four switches. D02's scraper hangs from them too, because it used to push up on the belt from the frame. That makes 37 cutting files, up from 30.

A [new test](tests/cad/test_sprung_decks.py) runs vertical lines through both halves of each drawing. Nothing fixed touches the floor while a corner, an end or a side of it sinks 1 mm, the most a switch may need to open. The whole floor can also sink 2.5 mm, except that D03's rubber flap meets a rail after 2 mm.

These gaps remain:

- **The wash rules have never run on a controller.** Their times are guesses, and nothing warns anyone before a wash starts.
- **Shorted status wires (closed in Wave 31 below).** Before Wave 31, a single status wire shorted to +24 V could still start a wash (`KEST1`'s after a reset, `STOW1`'s after D03's deck came down, or `KSAFE1`'s cutting the wait short). Wave 31 adds complementary NO/NC status pairs and latched wire-fault detection.
- **Choosing the deck switches.** No switch, spring or seal is chosen yet. The springs also hold up the deck itself, about 9 kg on each corner of D02, so a setting of 0.9 kg is a fine one and can drift. Forcing a stuck contact open takes 11 to 21 N on the switches we looked at ([Crouzet](https://media.crouzet.com/catalog/_datasheet/pdf/en/SW_MS_MI_831607_EN.pdf), [Omron](https://files.omron.eu/downloads/latest/datasheet/en/d4n_safety_limit_switch_datasheet_en.pdf), [Schaltbau](https://www.schaltbau.com/media/d80_en.pdf)). A 5 kg dog may put less than that on every corner.
- **Stuck deck switches.** Nothing finds one except pressing each corner by hand, which the manuals ask for before every test. Switches wired in series [can also hide each other's faults](https://www.leuze.com/en-us/contact-and-support/specialist-knowledge/safety-at-work/functions-and-applications-of-protective-devices/guards).
- **Paws on the frame.** The switches feel only what rests on the deck. A small dog with paws on a side rail, on D01's ramp or on D04's doorstep can still go unseen.
- **Belt tension.** No belt has a tensioner. The loops have 2 to 8 mm of slack, enough for the lower run to sag by 2 to 6 cm. On D02, a run that sags onto the fixed wash bar would also take weight off the deck switches.
- **D03's springs.** Two inputs are assumptions: how fast the spring rod moves, and where the deck's centre of mass is. The springs need 300 N and most of a 200 mm stroke, the most [Bansbach](https://www.bansbach.com/en/products/gas-springs/gas-traction-springs/gas-traction-spring-with-damping/) lists for its 19 mm size. They damp the fold only with the rod end down.
- **D03's splash wings.** The lean is an assumption: 30% of the dog's weight, 300 mm up the wing. It needs a bench test.
- **D03's latch.** No switch shows that the deck is unlatched. While a wing is out, an unlatched deck stays down. It comes up by itself once both wings are in.
- **Rinse water.** D01–D04 rinse with warm water, but no document says where it comes from.
- **Weights.** The estimates leave out most of the electrical parts. Each manual says which ones are counted.
- **D06.** It has no wire harness yet, and its conveyor has no brake. Nothing says how far the belt runs on after a stop, what starts a wash or what sets the conveyor's speed.

## Shorted status wires and welded command relays (Wave 31)

Waves 24 and 29 left two explicit single-fault electrical gaps: a single status wire shorted to `+24 V` could trick `MCU1` into starting a wash after a reset or a deck fold (or cutting the 10 s clear-deck wait short), and `KCMD1` was a single ordinary relay whose welded NC contact would defeat restart blocking whenever a command stuck on. This wave closes both gaps in the schematics, sub-BOMs, build manuals, wash controller, and `1 ms` HIL suites.

- **Paired NO/NC status wires (`D01`–`D04`).** Every safety relay (`KEST1`, `KSAFE1`, and D02's `KWALK1`) now reports both its `Y32` output and its potential-free NC auxiliary contact (`41-42`, or `51-52` on D02's 4-NO `KSAFE1`), and D03's fold switch (`STOW1`) upgrades to a `3 NC + 1 NO` positive-opening block so the deck state arrives as a complementary NC/NO pair (`8` hinge wires). D03 and D04 also gain `LED1` beside `RST1`.
- **Latched wire fault past contact stagger.** In [`wash_controller.py`](src/dog_machines/wash_controller.py), any NO/NC disagreement immediately switches every command off (immediately wiping pending visits on any `KEST1` or `STOW1` disagreement so a `< 50 ms` bounce cannot preserve `owed`, while preserving pending visits during brief `KSAFE1`/`KWALK1` switching stagger); a `50 ms` leaky-bucket fault counter (`SKEW_MS`) catches both persistent and chattering faults, latching `wire_fault`, lighting `LED1`, and holding washes off until power is cycled. [`wash_sweep.py`](src/dog_machines/wash_sweep.py) now exercises both the `< skew_ms` stagger window (`skew_ms = 2`) and open-circuit breaks + `+24 V` shorts on every paired status wire from every reachable state (`1,761` states on D01/D04, `9,876` on D02, `3,050` on D03 — over `2.8 million` transitions checked with zero unrequested washes or shortened waits).
- **Two force-guided command-off relays in series (`D01`–`D04`, `D06`).** `KCMD1` and `KCMD2` are now independent IEC 61810-3 Class A force-guided relays (such as an Omron G7SA-2A2B) driven by separate diode-OR feeds from `MCU1`, with their NC contacts wired in series inside every `KSAFE1` and `KWALK1` start loop (`Y1`–`Y2`). If either contact welds shut while a command is stuck on, the other still blocks restart.
- **`30`-scenario HIL suite & `15,002`-case timing sweep.** [`safety_hil.py`](src/dog_machines/safety_hil.py) and [`d06_hil.py`](src/dog_machines/d06_hil.py) add `HIL-28` (D02 E-stop reset with `KCMD1` welded closed), `HIL-29` (D02 walk-key pull with `KCMD1` welded closed), and `HIL-30` (D06 pull-cord reset with `KCMD1` welded closed) (`ALL_30_SIMULATED_PASS`). [`hil_sweep.py`](src/dog_machines/hil_sweep.py) appends a `kcmd_weld` group on all four residential machines (`15,002` total cases, preserving all published IDs `1`–`3066`/`3122`/`5664`).

| Wires in the manual | D01 | D02 | D03 | D04 |
|---|---:|---:|---:|---:|
| Wave 29 | 45 | 70 | 45 | 41 |
| Wave 31 | 52 | 80 | 56 | 50 |

Remaining electrical/control gaps (in addition to the mechanical items carried from Wave 30):

- **Dormant first command-relay weld (closed in Wave 32 below).** Series `KCMD1`/`KCMD2` survive any single welded NC contact, and Wave 32 wires their mechanically linked `33-34` NO contacts back to `MCU1` for continuous runtime EDM.
- **Remaining sensor edge cases.** The `50 ms` switching-stagger window is an unmeasured assumption, a short-to-`0 V` across `DP1` can still mask a clogged filter, and simultaneous double faults across both wires of a pair are not modeled.
- **Unbuilt hardware & D06.** The wash rules have never run on a controller, D06 still has no wire harness or conveyor brake, and all hardware remains `unmeasured`.

## Command-relay runtime EDM & paired-status fault HIL (Wave 32)

Wave 31 put two IEC 61810-3 Class A force-guided relays (`KCMD1`, `KCMD2`) in series inside every start loop so a single welded NC contact could never defeat restart blocking, but a silent first weld stayed invisible between manual bench checks. Wave 32 wires each command relay's mechanically linked NO contact (`KCMD1:33-34`, `KCMD2:33-34`) to optocoupled `MCU1` inputs for continuous passive External Device Monitoring (EDM) and expands the `1 ms` HIL suite to `33` scenarios.

- **Forcibly-guided `33-34` NO EDM wiring (`D01`–`D04`, `D06`).** On `D01`–`D04`, `+24 V` logic supply (`F4 0.5 A`) feeds `KCMD1:33` and `KCMD2:33`, and `KCMD1:34`/`KCMD2:34` return through `TB2` to optocoupled `MCU1` inputs (`KCMD1_NO_IN`, `KCMD2_NO_IN`). `D06` declares the matching EDM nets (`NET-D06-EDM1`, `NET-D06-EDM2`) and fault indicator (`LED1`) while keeping its missing harness, conveyor brake, and wash rules honestly out of scope. Pre-power gates (`PPG-*-02`/`06`/`D03-07`) and `CTP-01` (`kcmd_edm_fault_latches_off`) verify EDM isolation and latch behavior.
- **Continuous passive EDM in `wash_controller.py` & `wash_sweep.py`.** `MCU1` compares both `kcmd1_no` and `kcmd2_no` against its commanded load state on every tick without pulsing load enables at power-up: idle shorts or stuck drivers immediately hold off all loads and latch `LED1` at `50 ms` (`SKEW_MS`), while a dormant NC weld (mechanically blocking `33-34` NO under IEC 61810-3 Class A) or broken coil/EDM wire latches `LED1` and cuts every command at `50 ms` (while healthy relays close in an assumed `10 ms`, `KCMD_SWITCH_MS`, and dog entry/E-stop/deck fold still cut immediately). [`wash_sweep.py`](src/dog_machines/wash_sweep.py) checks open/short faults on both EDM wires across every reachable state (`2,393` states on D01/D04, `12,296` on D02, `3,738` on D03 — over `3.5 million` transitions checked).
- **`33`-scenario HIL suite (`HIL-31`–`HIL-33`) & Godot 4.7.2 HIL Console.** [`safety_hil.py`](src/dog_machines/safety_hil.py) and [`d06_hil.py`](src/dog_machines/d06_hil.py) add `HIL-31` (`D02` paired `KSAFE1` NC status-wire `+24 V` short latching `LED1` at `50 ms` and staying locked after the short clears), `HIL-32` (`D02` dormant `KCMD1` NC weld detected via runtime EDM at `50 ms`), and `HIL-33` (`D06` dormant `KCMD1` NC weld detected via runtime EDM at `50 ms`, blocking a retry at `140 ms`) (`ALL_33_SIMULATED_PASS`), synced into the `10`-panel `D02` and `9`-panel `D06` timing diagrams and Godot 4.7.2 `catalog.json`.

| Wires in the manual | D01 | D02 | D03 | D04 |
|---|---:|---:|---:|---:|
| Wave 31 | 52 | 80 | 56 | 50 |
| Wave 32 | 56 | 84 | 60 | 54 |

Remaining assumptions and gaps: both the `10 ms` command-relay switch time (`KCMD_SWITCH_MS`) and `50 ms` mismatch window (`SKEW_MS`) remain unmeasured simulation assumptions pending physical bench testing; simultaneous double faults across both relays or both wires of a status pair are outside single-fault scope; and D06's dual-rail harness, conveyor brake, and wash rules are closed in Wave 33 below.

## D06 commercial tunnel control & harness parity (Wave 33)

Wave 32 left `D06` without a point-to-point wiring harness, a conveyor brake, paired NO/NC relay status readbacks, `DIAL1` speed control, or wash-start rules. This wave brings the `Tier C` commercial tunnel to full control, brake, harness, and HIL parity alongside `D01`–`D04` while keeping its commercial boundaries (no residential DXF/intake pack, unmeasured UV-C exposure) explicit.

- **16 N·m spring-applied conveyor brake (`SPR_BRK`) & dual-rail safety schematic:** [`belts.py`](src/dog_machines/belts.py) adds `D06_BRAKE_NM = 16.0`, `D06_ROLLERS_KG = 9.8`, `D06_BELT_KG = 35.46`, and `D06_BRAKE_MPS2 = 12.534` (reconciled to `197.6 kg` unchanged). [`safety_wiring.py`](src/dog_machines/safety_wiring.py) wires `SPR_BRK` through its own contacts on `KSAFE1:44` and `KWALK1:24` (plus `CONV_M:BRK_OUT` on `0 V`), keeps `UV_SH` fail-closed on `UVC_H`, adds `DIAL1`, `FAN1` tach, and paired NO/NC status readbacks (`KEST1`, `KSAFE1`, `KWALK1`), and appends `FMEA-D06-09`–`FMEA-D06-13` (preserving `FMEA-D06-01`–`08`). [`sub_bom.py`](src/dog_machines/sub_bom.py) upgrades `D06` to `22` harness-rated electrical rows (`AC_GFCI` 240 V/10 A, isolated `48 V 10 A` + `24 V 20 A` `PSU1`, `F1`–`F11`, `TB1`–`TB4`, dual-NO `RST1`, `16 N·m` `SPR_BRK`).
- **89-wire dual-rail build manual, harness SVG & commercial shop checklist:** [`docs/D06_BUILD_AND_WIRING_MANUAL.md`](docs/D06_BUILD_AND_WIRING_MANUAL.md), [`docs/manuals/d06_harness_diagram.svg`](docs/manuals/d06_harness_diagram.svg), [`docs/D06_SHOP_CHECKLIST.md`](docs/D06_SHOP_CHECKLIST.md), and [`machines/d06/build-manual.json`](machines/d06/build-manual.json) specify `89` point-to-point wires (`W-D06-01`–`W-D06-89`) across `4` DIN strips (`TB1`–`TB4`, `87` terminals) with galvanic `48 V` (`TB2:46-49`, `TB4:1-2`) vs `24 V`/logic (`TB2:1-45`, `TB4:3-10`) separation enforced by validator, dual-NO `RST1` (`KEST1:S33-S34` + `KSAFE1:S33-S34`), closed isolated `24 V` `SPR_BRK` return loop (`TB4:8-10`), isolated `TB4:5`/`TB4:6` `40 °C` `TFUSE1 -> UVC_H`, `6` pre-power multimeter gates (`PPG-D06-01`–`06`), and `6` assembly stages (`STG-D06-01`–`06`).
- **Manual-reset wash/walk rules & exhaustive bounded sweep:** [`wash_controller.py`](src/dog_machines/wash_controller.py) adds `RULES["d06"]` (`CONV_M` + `MAC_P` for `15 s`, then `CONV_M` + `UVC_H` for `25 s`, `manual_ksafe_reset=True`, `walk_load={"CONV_M"}`) with a `ready` latch so pausing between `RST1` #1 (`KEST1`) and `RST1` #2 (`KSAFE1`) never counts as a dog visit, and resets `clear_ms` on any status-pair disagreement so a broken `ksafe1_nc`/`kwalk1` wire can never shorten the clear wait. [`wash_sweep.py`](src/dog_machines/wash_sweep.py) exhaustively checks all five powered machines (`d01`: `2,363`, `d02`: `12,088`, `d03`: `3,706`, `d04`: `2,363`, **`d06`: `13,456` states** — `5,875,568` total transitions, `0` violations).
- **`36`-scenario HIL suite (`HIL-34`–`HIL-36`) & `6/6` Godot Build Guides:** [`d06_hil.py`](src/dog_machines/d06_hil.py) and [`safety_hil.py`](src/dog_machines/safety_hil.py) add `HIL-34` (`FMEA-D06-10`: `16 N·m` `SPR_BRK` `2.2 m/s` stop in `293.18 mm <= 350 mm` and `0.45 m/s` wash stop in `28.55 mm <= 50 mm` after `BRK_OUT` stays stuck closed at `cmd_off`), `HIL-35` (paired `KSAFE1:52` NC `+24 V` short latching `LED1` in `50 ms` and holding `MAC_P`/`UVC_H` at `0 V`), and `HIL-36` (`WKEY1` inserted with `DIAL1` at `75%` holding `CONV_M` at `0 V` until `DIAL1` returns to zero) (`ALL_36_SIMULATED_PASS`), updating the `12`-panel [`d06_hil_timing_diagram.svg`](docs/manuals/d06_hil_timing_diagram.svg) and adding `D06 (6)` to the Godot 4.7.2 Build Guide (`3 × 2` selector) with reconciled `960 W` / `36 W` brake power.

| Wires in the manual | D01 | D02 | D03 | D04 | D06 |
|---|---:|---:|---:|---:|---:|
| Wave 32 | 56 | 84 | 60 | 54 | — |
| Wave 33 | 56 | 84 | 60 | 54 | 89 |

![D06 Commercial Tunnel Dual-Rail 89-Wire Harness Diagram](docs/manuals/d06_harness_diagram.svg)

Remaining D06 commercial boundaries: `D06` remains an unmeasured `Tier C` concept study with no residential DXF or bench-intake pack; `hil_sweep.py` covers residential `D01`–`D04` only (`wash_sweep.py` covers `D01`–`D04` and `D06`); and UV-C shielding/exposure, sanitary macerator flow, and physical `31 ms` brake grip / `10 ms` EDM / `50 ms` stagger timing remain unmeasured simulation assumptions.

## Interactive Godot 4.7.2 Simulator

Open [`godot/project.godot`](godot/project.godot) in **Godot 4.7+** and press **F5** (compiled `.glb` models from OpenSCAD—including all six `D01`–`D06` machines, `ctp_test_rig.glb`, and `printable_stls_kit.glb`—are tracked in `godot/assets/models/` and loaded directly at runtime via `GLTFDocument`, so the project works immediately after `git clone` with zero pre-cached `.godot/` files).

| Flagship `D02` Articulated Walk & Sparklines | `D02` Clickable BOM/STO Subassembly Inspector |
|---|---|
| ![D02 Walk](renders/godot_d02_walk.png) | ![D02 Inspector](renders/godot_d02_inspector.png) |

| `D02` Exploded + X-Ray Cutaway & Rinse Spray | `D03` Large-Dog Out-of-Envelope & Odor Fault |
|---|---|
| ![D02 Exploded](renders/godot_d02_exploded.png) | ![D03 Warning](renders/godot_d03_large_warning.png) |

**Interactive Controls & Simulator Features:**
- **Keys `1`–`6` / Left Panel:** Switch between `D01`–`D06`; press **`Tab`** (or click **Showroom (Tab)**) to compare all six OpenSCAD assemblies side by side.
- **Safety HIL Console (`H`):** Open the selected machine’s simulated fault cases. Choose a machine and case, jump directly via **Pause at an event** markers, step with `[` / `]`, scrub the step-held/continuous oscilloscope graph, or toggle playback with `Space`. All 36 traces (`HIL-01`–`HIL-36`) include discrete step-held channels and semantic event jumps across `D01`–`D06` (including the D03 fold `HIL-10`, D01 drum return `HIL-13`, D04 rooftop damper `HIL-16`, D06 shutter `HIL-20` and `HIL-22`, welded-`KCMD1` single-fault checks `HIL-28`–`HIL-30`, paired status-wire latches `HIL-31` & `HIL-35`, runtime `KCMD1` EDM weld detection `HIL-32`–`HIL-33`, D06 `16 N·m` `SPR_BRK` stop `HIL-34`, and D06 `DIAL1` zero-start guard `HIL-36`). Press `Esc` to return to the previous machine.
- **Interactive Build Guide (`B`, `[` / `]`):** Step progressively through all `6/6` machines — `D01` (Stages `1–7`), `D02` (Stages `1–8`), `D03` (Stages `1–7`), `D04` (Stages `1–7`), `D05` (Stages `1–7`), and commercial `D06` (Stages `1–6`) — with cyan-highlighted active subassemblies, auto-X-ray chassis for under-deck assembly stages, solid completed assemblies, translucent blueprint-ghosted upcoming parts, numbered shop steps and safety warnings across all six concepts, plus synced `FJ-*` torques, `TS-*` tolerances, DXFs, and desktop-FDM STLs on residential `D01`–`D05` (`Esc` exits cleanly).
- **Interactive `D03` Fold / Stow Deck (`F`):** On compact wall-mount `D03`, toggle **Fold / Stow Deck (`F`)** to fold the hinged `726 mm` slat deck and front feet smoothly `+88°` upright (with live kinematic outboard `STRUT1` lift springs, `280 mm` upper cabinet depth / `757 mm` folded base vs `1280 mm` deployed, automatically locking Exploded View while stowed) after both splash wings swing in, engaging the live `STOW1` Hardware-STO lockout (`0 W` actuators, continuous `24 W` standby+blower). Folding ends the cycle, so lowering the deck starts nothing. The viewer folds the deck in under a second; the calculated time is 9.3 s.
- **Interactive Desktop-FDM Printable Kit (`P`):** Inspect all `20` desktop-FDM parts (`D01` violet-indigo, `D02` sky-cyan, `D03` emerald, `D04` rose-magenta, `D05` amber) in `printable_stls_kit.glb` seated at `Z = 0` on a `4 × 5` platter inside a live `250 × 210 × 210 mm` build-volume wireframe cage; click any part to highlight it, slide the FDM envelope around it, and view material, print profile, `0` degenerate triangles, and FDM-vs-CNC fit notes.
- **Bench rig (`T`)** — Inspect the six fixtures and review protocol targets on D01–D05. Use `[` and `]` to move the cradle or step through openings when **CTP-02** or **Gap gauge** is selected, open **Aprons** / **Grate** cross-sections inside **CTP-02**, or select **Timer clamp**, **Pedal adapter**, or **Tracer shroud** on any residential deck for static CAD fit diagrams. The live cycle pauses during inspection. Press `Esc` to clear a selection or `T` to exit.
- **Clickable 3D Subassembly & Fixture BOM/STO Inspector (`Left-Click` / `Esc`):** Click any 3D subassembly on `D01`–`D06` (or any `CTP` fixture in Test-Rig mode) to highlight it in cyan and inspect its reconciled Sub-BOM mass, component breakdown, DXF plate references (`D01`–`D05`), zero-software Hardware-STO cutoff path, and `CTP-01`–`CTP-06` protocol links (`Esc` or empty click clears).
- **Articulated 4-Leg Canine Rig & Dog Size Envelopes:** Switch between `Small (~8 kg)`, `Medium (~22 kg)`, and `Large (~38 kg)`—drives a dynamically scaled 4-leg articulated dog rig (diagonal trot gait on `WALK`, rear-squat relief posture on `POTTY_PAUSE`, smooth deck exit on unoccupied wash phases; transitions cleanly to the rigid OpenSCAD `dog_proxy` above `20%` Exploded View) plus color-coded clearance wireframes (green = pass, red = explicit overflow alert such as `Large` on compact `D03`).
- **Walk → Potty → Clean Cycle, Fluid Visualizer & Live Sparklines:** Toggle **Auto Cycle (`Space`)** or jump directly to `Idle`, `Walk`, `Potty Pause`, `Waste Capture`, `Wash & Dry`, or `Odor Purge`, adjust walk speed, observe warm-rinse spray droplets & air-knife streaks (halting instantaneously whenever occupancy/STO interlocks trip), and monitor the live 30-second rolling Odor (`0–40 ppm`) & analytical Electrical Power (`0 W` on `D05`; up to `255 / 288 W` on `D02`) sparkline chart.
- **CAD Inspection:** Scrub **Exploded View (`E`)**, toggle **X-Ray Frame Cutaway (`X`)**, dog clearance wireframe, and airflow/spray/odor particles.
- **Safety Fault Injection:** Clear a trip with **Reset (`S`)**, then start a phase again. Test `Occupancy Override` (locks waste gate/scraper/wash and cuts spray immediately if a dog is detected, shading crimson STO-halt bands on the live graph), `Paw / Tail Guard Trip`, `Walk Key Pulled` (stops the motor belt on `D02` and `D06`), `Power Loss` (zero-speed brake & `0 W` power drop), and `Odor Fan Off` (watch simulated odor ppm climb above `10 ppm` and amber plume escape).
- **Camera:** Left-drag to orbit, right/middle-drag to pan, scroll to zoom, `R` to reset.

## Quick Verification & Rebuild Commands

All Python scripts use strictly **stock Python 3.11+ stdlib** (zero third-party pip dependencies):

```bash
# 1. Zero-dependency Python unit tests (schemas, envelopes, STL->GLB, sub-BOMs, safety schematics, bench packs, nesting & HIL)
PYTHONPATH=src python3 -m unittest discover -s tests/unit -v

# 2. Validate all 12 parity & schema ledgers (profiles, Home-Fit, sub-BOMs, safety, DXFs, bench packs, rig + CTP zone/fixture fits, printables, intake, build manuals, stock nesting & safety HIL)
PYTHONPATH=src python3 -m dog_machines.ledger --check
PYTHONPATH=src python3 -m dog_machines.home_fit --check
PYTHONPATH=src python3 -m dog_machines.sub_bom --check
PYTHONPATH=src python3 -m dog_machines.safety_wiring --check
PYTHONPATH=src python3 -m dog_machines.dxf_packs --check
PYTHONPATH=src python3 -m dog_machines.bench_pack --check
PYTHONPATH=src python3 -m dog_machines.test_rig --check
PYTHONPATH=src python3 -m dog_machines.printable_stls --check
PYTHONPATH=src python3 -m dog_machines.bench_intake --check
PYTHONPATH=src python3 -m dog_machines.build_manual --check
PYTHONPATH=src python3 -m dog_machines.sheet_nesting --check
PYTHONPATH=src python3 -m dog_machines.safety_hil --check
# Every order of events on the D01-D04 and D06 wash rules:
PYTHONPATH=src python3 -m dog_machines.wash_sweep
# Optional standalone CTP zone/fixture-fit verifier (already checked inside test_rig --check):
# PYTHONPATH=src python3 -m dog_machines.zone_fit --check

# 3. Recompile OpenSCAD 3D models, 37 2D DXF plates, 6 CTP fixtures & 20 FDM printables and run non-mutating CAD tests
PYTHONPATH=src python3 -m dog_machines.scad_pipeline --machine all --render-png
PYTHONPATH=src python3 -m dog_machines.dxf_packs --build
PYTHONPATH=src python3 -m dog_machines.test_rig --build
PYTHONPATH=src python3 -m dog_machines.printable_stls --build
PYTHONPATH=src python3 -m unittest discover -s tests/cad -v

# 4. Godot 4.7+ headless verification suite (works on a clean clone with no .godot/ cache)
godot --headless --audio-driver Dummy --path godot --script res://scripts/headless_verify.gd
```

## Open-Source Software Credits

This personal hobby study builds on open-source software and standards:
- [OpenSCAD](https://openscad.org/) — parametric CSG 3D modeling (`cad/lib/` and `cad/machines/`)
- [Godot Engine](https://godotengine.org/) (`4.7.2`, `GL Compatibility`) — interactive 3D simulator, runtime `GLTFDocument` loader, and headless verification
- [Python 3](https://www.python.org/) — zero-dependency stdlib validation, binary STL parsing, and glTF 2.0 `.glb` assembly
- [glTF 2.0 Specification](https://registry.khronos.org/glTF/) — portable multi-node PBR binary 3D mesh container
