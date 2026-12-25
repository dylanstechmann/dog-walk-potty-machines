# `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit (Zero Live Dogs)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `simulation_rehearsal_only: true`, `hardware_status: "unmeasured"`, `bench_measurements: []`). This agent-run preview covers D01–D05 and awaits owner review. No physical testing has taken place.

![CTP-01..06 OpenSCAD Test-Rig Kit](../renders/ctp_test_rig.png)

## 1. Kit CAD Summary

- **OpenSCAD Source:** [`cad/test_rig/ctp_test_rig.scad`](../cad/test_rig/ctp_test_rig.scad)
- **Multi-Node 3D Bundle:** [`godot/assets/models/ctp_test_rig.glb`](../godot/assets/models/ctp_test_rig.glb) (`6` single-body fixtures, `3394` triangles)
- **Portable Unloaded Kit Mass:** **`6.31 kg`** (modeled cradle limit of `67.5 kg` `CTP-06` static deadweight; splash funnel inner cone **`535.2 mL`**; shroud aperture **`220 × 220 mm`**)
- **Layout Audit:** Kit envelope `720.0 × 886.0 × 220.0 mm`, **`0`** floor clips (`|min_z| <= 1.0 mm`), **`0`** inter-fixture AABB overlaps, `1` connected solid per fixture

## 2. Six Modular Qualification Fixtures

| Part Name | Protocols | Process / Material | Size (`X × Y × Z` mm) | Est. Mass | Purpose |
|---|---|---|---|---:|---|
| `occupancy_dummy_ballast_cradle` | CTP-01, CTP-06 | CNC/bolted frame + rubber foot pads (`aluminum_6061_and_hdpe`) | `420 × 360 × 220` | 4.20 kg | Models the CTP-01 occupancy load and CTP-06 proof ballast up to 67.5 kg. Pad contact and capacity are unverified. |
| `paw_pinch_go_nogo_gauge` | CTP-02 | FDM 3D print (0.2 mm layers, 4 perimeters) (`petg_fdm`) | `210 × 80 × 22` | 0.14 kg | Verifies <= 3.0 mm (D02) and <= 3.5 mm (D05) slat gaps, rejects >= 4.0 mm claw gaps, and probes roller aprons with an integral 12 mm probe spine. |
| `sto_drop_timer_mount` | CTP-01, CTP-03 | FDM 3D print + M5 split-ear through-bolt + 4 mm D02 shim (`petg_fdm`) | `146 × 110 × 95` | 0.22 kg | Clamps onto D05 (32 mm) or D02 (28 mm with 4 mm shim) stanchions via twin M5 split ears to time <= 25 ms STO drop and <= 0.5 s drum spring closure. |
| `pedal_abuse_load_adapter` | CTP-01 | 100%-infill PETG-CF (~0.45 kg) or CNC 6061-T6 (~0.95 kg) (`petg_cf_or_6061`) | `160 × 64 × 76` | 0.45 kg | Slim 64 mm U-saddle engaging D05's 34x34x14 mm foot treadle (with overhead Z=34 mm locking pin) and crane-scale eye for 150 N lockout proof (requires outboard pedal clearance). |
| `thermal_and_splash_probe_bracket` | CTP-04, CTP-06 | FDM 3D print + slotted Ø6.5 mm K-type thermocouple clip (`petg_and_silicone`) | `230 × 170 × 178` | 0.52 kg | Holds slotted K-type thermocouple clip and >= 500 mL (535 mL cone) calibrated splash funnel for D02 <= 40 C rinse/PSU splash and D05 <= 45 C eddy-disc tests. |
| `smoke_tracer_plenum_shroud` | CTP-05 | FDM 3D print + EPDM base seal + D05 reducer gasket collar (`petg_fdm`) | `256 × 256 × 170` | 0.78 kg | 220x220 mm inner opening clears D02's Ø188 mm carbon port & rear relief slots (uses removable EPDM reducer gasket on D05's 120 mm charcoal chimney) with Ø72 mm anemometer collar. |

## 3. Residential cradle preview

Press **T** in Godot and choose D01–D05. **Kit** shows the six loose fixtures. Choose **Rear**, **Center** or **Front** to move the empty cradle along the stationary slats. D03 uses the deployed deck. D06 has no residential intake template.

### Footprint and proof ballast

The footprint screen requires at least 200 mm of spare length and 50 mm of spare width across the entire profile envelope. These are total differences. The slat span below is shorter.

CTP-06 compares the [intake target](BENCH_MEASUREMENT_INTAKE.md) with the modeled ballast limit of 67.5 kg. Both numbers describe deadweights. The estimated empty cradle mass is separate and gives no extra capacity. A zero margin means the target exactly equals the limit. No load or pad contact is verified.

| Machine | Profile L × W (mm) | Spare L × W (mm) | Footprint | Timer clamp | CTP-06 target | Margin |
|---|---:|---:|---|---|---:|---:|
| D01 | 1320 × 560 | 900 × 200 | Within limits | Unassessed | 67.5 kg | +0.0 kg |
| D02 | 1190 × 560 | 770 × 200 | Within limits | 28 mm + 4 mm shim | 67.5 kg | +0.0 kg |
| D03 | 1000 × 480 | 580 × 120 | Within limits | Unassessed | 39.0 kg | +28.5 kg |
| D04 | 1340 × 580 | 920 × 220 | Within limits | Unassessed | 72.0 kg | **Blocked (-4.5 kg)** |
| D05 | 1280 × 540 | 860 × 180 | Within limits | 32 mm direct | 67.5 kg | +0.0 kg |

### Level cradle above the slats

The agent-run preview reads the upper faces of the deployed belt mesh. The three positions are 10%, 50% and 90% of the available travel with the 420 × 360 mm footprint inside the slat span. Each pair of 60 mm pads spans the same longitudinal interval. The rigid, horizontal cradle rests at the higher of the two projected slat peaks. A gap means the lower pair would float in this pose. A zero gap only means the peaks agree. The projection bridges drainage slots and omits pad compression, load distribution, tilt and interference with other parts.

| Machine | Upper slat span | Rear pose gap | Center pose gap | Front pose gap |
|---|---:|---:|---:|---:|
| D01 | 752.5 mm | 0.06 mm | 2.93 mm | 13.52 mm |
| D02 | 1099.0 mm | 0.00 mm | 0.00 mm | 0.00 mm |
| D03 | 584.5 mm | 2.18 mm | 4.11 mm | 9.76 mm |
| D04 | 752.5 mm | 0.05 mm | 2.56 mm | 11.85 mm |
| D05 | 752.5 mm | 0.08 mm | 3.93 mm | 18.06 mm |

## 4. Protocol assignments

Select a protocol in Godot to inspect its targets and assigned fixtures. All hardware remains unmeasured. A fixture assignment describes the intended comparison only.

### [D01 checklist](D01_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 45 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (wide_rubber_leveling_feet_and_rear_wall_tether) |

### [D02 checklist](D02_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.0 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 55 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (antislip_leveling_feet_and_rear_wall_antitip_brackets) |

### [D03 checklist](D03_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 40 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (39.0 kg) with < 3 deg tilt (wall_stud_french_cleat_rails_with_damped_gas_struts) |

### [D04 checklist](D04_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 80 CFM target |
| CTP-06 | **CTP-06 blocked with this kit. The 72.0 kg target exceeds the 67.5 kg cradle limit by 4.5 kg.** | Static 1.5x max dog load (72.0 kg) with < 3 deg tilt (heavy_gravity_base_with_lockable_transport_casters) |

### [D05 checklist](D05_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, D05 Foot-Pedal 150 N Lockout Load Adapter | Pedal resists 150 N foot force without rotating drum under 5 kg dummy deck load |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + zero exposed roller nip points |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Rotary drum returns flush against EPDM gasket in <= 0.5 s on pedal release |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Zero liquid leakage past sloped birch/stainless drip tray during 500 mL rinse test |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Water-seal urine siphon holds airtight barrier and charcoal cartridge swaps tool-free |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle, Thermal Probe & 500 mL Splash Funnel Stand | Static 67.5 kg proof load (< 3 deg tilt) and eddy copper disc stays <= 45 C during 20 min spin |

## 5. Verification & Rebuild Commands

```bash
PYTHONPATH=src python3 -m dog_machines.test_rig --build
PYTHONPATH=src python3 -m dog_machines.build_manual --build
PYTHONPATH=src python3 -m dog_machines.home_fit
PYTHONPATH=src python3 -m dog_machines.test_rig --check
PYTHONPATH=src python3 -m unittest discover -s tests/cad -p test_ctp_test_rig.py -v
```
