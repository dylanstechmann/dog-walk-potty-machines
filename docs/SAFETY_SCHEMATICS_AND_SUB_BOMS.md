# Hardware Safety Schematics, Single-Fault FMEAs & Reconciled Sub-BOMs (`D01`–`D06`)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All wiring netlists, mechanical interlock diagrams, single-fault FMEAs, sub-BOM masses, and `CTP-01`–`CTP-06` bench-test protocols remain **analytical concepts pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`).

## 1. Cross-Catalog Safety & Sub-BOM Summary

| ID | Safety Architecture | Reconciled Mass | CAD Parts | Unmodeled Fasteners (`cad_modeled: false`) | FMEA Cases | Hardware Schematic |
|---|---|---:|---:|---:|---:|---|
| **D01** | `dual_channel_24v_sto_rear_dock` | `68.5 kg` (Δ `+0.00`) | `39` | `8` schedules | `7` | [SVG](schematics/d01_safety_schematic.svg) / [`safety-wiring.json`](../machines/d01/safety-wiring.json) |
| **D02** | `dual_channel_24v_sto_underdeck_washdown` | `72.0 kg` (Δ `+0.00`) | `48` | `10` schedules | `8` | [SVG](schematics/d02_safety_schematic.svg) / [`safety-wiring.json`](../machines/d02/safety-wiring.json) |
| **D03** | `dual_channel_24v_sto_wall_foldaway` | `48.0 kg` (Δ `+0.00`) | `34` | `7` schedules | `7` | [SVG](schematics/d03_safety_schematic.svg) / [`safety-wiring.json`](../machines/d03/safety-wiring.json) |
| **D04** | `dual_channel_24v_sto_enclosed_pod` | `92.0 kg` (Δ `+0.00`) | `63` | `7` schedules | `7` | [SVG](schematics/d04_safety_schematic.svg) / [`safety-wiring.json`](../machines/d04/safety-wiring.json) |
| **D05** | `zero_electronics_pure_mechanical_interlock` | `52.0 kg` (Δ `+0.00`) | `38` | `5` schedules | `5` | [SVG](schematics/d05_safety_schematic.svg) / [`safety-wiring.json`](../machines/d05/safety-wiring.json) |
| **D06** | `industrial_240v_sto_commercial_tunnel` | `165.0 kg` (Δ `+0.00`) | `44` | `7` schedules | `7` | [SVG](schematics/d06_safety_schematic.svg) / [`safety-wiring.json`](../machines/d06/safety-wiring.json) |

## 2. Flagship Contrast: `D02` Hardware-STO vs. `D05` Zero-Electronics Mechanical Interlock

### `D02` Under-Deck Washdown Belt (Automated Tier A Flagship)
![D02 Safety Schematic](schematics/d02_safety_schematic.svg)

### `D05` Zero-Electronics Passive Gravity-Slat Unit (0 W Track 2 Champion)
![D05 Safety Schematic](schematics/d05_safety_schematic.svg)

## 3. What Opens and Closes Each Relay

A relay that feeds a load never closes while an actuator command is on, so every restart needs a new command.

| Relay | Machines | Feeds | Opens when | Closes when |
|---|---|---|---|---|
| `KEST1` | D01–D04, D06 | `KSAFE1` and `KWALK1` | The E-stop, apron, portal bar or pull cord trips, or mains power fails | `RST1` is pressed and let go |
| `KSAFE1` | D01–D04, D06 | Every actuator | A dog is detected, `KEST1` opens, the walk key goes in, or the D03 deck unlatches | Every command is off and every input is healthy. D01–D04 also wait until the inputs have stayed healthy for `1000 ms`. D06 waits for a second press of `RST1` |
| `KWALK1` | D02, D06 | Only the walking belt | The walk key is pulled, or `KEST1` opens | The walk key is in and every command is off |

`MCU1` has a separate command for every actuator. `KCMD1` senses them all and blocks `KSAFE1` and `KWALK1` from closing while one is on. It cannot close either relay or hold one closed, and it is not safety-rated.

## 4. Canine Test Protocol Traceability (`CTP-01`–`CTP-06` — All `unmeasured`)

| Test ID | Protocol Focus | Hardware Status |
|---|---|---|
| **CTP-01** | Occupancy Interlock Zero-Motion Proof (STO relay / mechanical weight latch) | `unmeasured` |
| **CTP-02** | Paw/Tail Pinch & Slat-Gap (`<= 3.5 mm`) Probe Clearance | `unmeasured` |
| **CTP-03** | Mains Power-Loss Safe-Stop / Torsion-Spring Fail-Closed Proof | `unmeasured` |
| **CTP-04** | `40 °C` Mechanical Thermal Cutoff & Splash/Liquid Containment Proof | `unmeasured` |
| **CTP-05** | Negative-Pressure Carbon Airflow / Passive Siphon Odor Seal Proof | `unmeasured` |
| **CTP-06** | `1.5×` Max Dog Load Tip/Slide & Wall-Anchor Structural Proof | `unmeasured` |

## 5. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.sub_bom --check
PYTHONPATH=src python3 -m dog_machines.safety_wiring --check
```
