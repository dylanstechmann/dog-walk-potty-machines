# `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit (Zero Live Dogs)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `simulation_rehearsal_only: true`, `hardware_status: "unmeasured"`, `bench_measurements: []`). This test-rig kit is designed so physical bench safety screening of `D02` and `D05` can be performed with deadweights, gauges, thermocouples, and smoke tracers without ever putting a live dog at risk.

![CTP-01..06 OpenSCAD Test-Rig Kit](../renders/ctp_test_rig.png)

## 1. Kit CAD Summary

- **OpenSCAD Source:** [`cad/test_rig/ctp_test_rig.scad`](../cad/test_rig/ctp_test_rig.scad)
- **Multi-Node 3D Bundle:** [`godot/assets/models/ctp_test_rig.glb`](../godot/assets/models/ctp_test_rig.glb) (`6` fixtures, `3366` triangles)
- **Portable Unloaded Kit Mass:** **`6.01 kg`** (ballast cradle rated up to `67.5 kg` `CTP-06` static deadweight)
- **Layout Audit:** Kit envelope `710.0 × 760.0 × 220.0 mm`, **`0`** floor clips (`|min_z| <= 1.0 mm`), **`0`** inter-fixture AABB overlaps

## 2. Six Modular Qualification Fixtures

| Part Name | Protocols | Process / Material | Size (`X × Y × Z` mm) | Est. Mass | Purpose |
|---|---|---|---|---:|---|
| `occupancy_dummy_ballast_cradle` | CTP-01, CTP-06 | CNC/bolted frame + rubber foot pads (`aluminum_6061_and_hdpe`) | `420 × 360 × 220` | 4.20 kg | Applies repeatable 5.0 kg occupancy-trip ballast (CTP-01) and stackable 67.5 kg 1.5x tip/load deadweights (CTP-06) with 420x360 mm stance. |
| `paw_pinch_go_nogo_gauge` | CTP-02 | FDM 3D print (0.2 mm layers, 4 perimeters) (`petg_fdm`) | `210 × 80 × 22` | 0.14 kg | Verifies <= 3.0 mm (D02) and <= 3.5 mm (D05) slat gaps, rejects >= 4.0 mm claw gaps, and probes roller aprons with an integral Ø12 mm rod. |
| `sto_drop_timer_mount` | CTP-01, CTP-03 | FDM 3D print + M5 brass insert (`petg_fdm`) | `140 × 110 × 95` | 0.22 kg | Clamps onto D02 (28 mm) or D05 (32 mm) stanchions to time <= 25 ms STO voltage drop (D02) and <= 0.5 s rotary drum spring closure (D05). |
| `pedal_abuse_load_adapter` | CTP-01 | CNC 6061-T6 or 100%-infill PETG-CF (`aluminum_6061_or_petg_cf`) | `160 × 90 × 76` | 0.45 kg | Engages D05's 34x34 mm foot treadle with a crane-scale shackle eye to apply 150 N blocked-pedal force safely during occupied-deck lockout proof. |
| `thermal_and_splash_probe_bracket` | CTP-04, CTP-06 | FDM 3D print + K-type thermocouple clip (`petg_and_silicone`) | `180 × 120 × 140` | 0.38 kg | Holds K-type probe and 500 mL calibrated splash funnel for D02 <= 40 C rinse/PSU splash checks and D05 <= 45 C copper eddy-disc thermal tests. |
| `smoke_tracer_plenum_shroud` | CTP-05 | FDM 3D print + EPDM base seal strip (`petg_fdm`) | `220 × 180 × 165` | 0.62 kg | Seals over D02 rear relief slots or D05 charcoal chimney with Ø72 mm anemometer collar and Ø22 mm theatrical smoke-wand port. |

## 3. `D02` & `D05` Deck-Fit Verification

| Machine | Usable Deck (`L × W` mm) | Ballast Cradle (`L × W` mm) | Width Clearance | Length Clearance | Stanchion Clamp Fit | Result |
|---|---|---|---:|---:|---|---|
| **D02** | `1190 × 560` | `420 × 360` | `+200 mm` | `+770 mm` | `28 mm` (`PASS`) | **`PASS`** |
| **D05** | `1280 × 540` | `420 × 360` | `+180 mm` | `+860 mm` | `32 mm` (`PASS`) | **`PASS`** |

## 4. `CTP-01`–`CTP-06` Protocol Coverage Matrix (`hardware_status: unmeasured`)

| Protocol | Assigned Fixture(s) | `D02` Target Criteria | `D05` Target Criteria | Hardware Status |
|---|---|---|---|---|
| **CTP-01** | `occupancy_dummy_ballast_cradle`, `sto_drop_timer_mount`, `pedal_abuse_load_adapter` | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash | Pedal resists 150 N foot force without rotating drum under 5 kg dummy deck load | `unmeasured` |
| **CTP-02** | `paw_pinch_go_nogo_gauge` | <= 3.0 mm slat gap gauge pass + covered roller apron probe clearance | <= 3.5 mm slat gap gauge pass + zero exposed roller nip points | `unmeasured` |
| **CTP-03** | `sto_drop_timer_mount` | Zero unintended coast/crush on AC plug pull; passive brake/seal holds | Rotary drum returns flush against EPDM gasket in <= 0.5 s on pedal release | `unmeasured` |
| **CTP-04** | `thermal_and_splash_probe_bracket` | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay | Zero liquid leakage past sloped birch/stainless drip tray during 500 mL rinse test | `unmeasured` |
| **CTP-05** | `smoke_tracer_plenum_shroud` | Inward smoke-tracer draw into carbon plenum at rated 55 CFM target | Water-seal urine siphon holds airtight barrier and charcoal cartridge swaps tool-free | `unmeasured` |
| **CTP-06** | `occupancy_dummy_ballast_cradle`, `thermal_and_splash_probe_bracket` | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (antislip_leveling_feet_and_rear_wall_antitip_brackets) | Static 67.5 kg proof load (< 3 deg tilt) and eddy copper disc stays <= 45 C during 20 min spin | `unmeasured` |

## 5. Verification & Rebuild Commands

```bash
PYTHONPATH=src python3 -m dog_machines.test_rig --check
PYTHONPATH=src python3 -m unittest tests/cad/test_ctp_test_rig.py -v
```
