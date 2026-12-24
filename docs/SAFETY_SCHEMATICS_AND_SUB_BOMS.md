# Hardware Safety Schematics, Single-Fault FMEAs & Reconciled Sub-BOMs (`D01`–`D06`)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All wiring netlists, mechanical interlock diagrams, single-fault FMEAs, sub-BOM masses, and `CTP-01`–`CTP-06` bench-test protocols remain **analytical concepts pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`).

## 1. Cross-Catalog Safety & Sub-BOM Summary

| ID | Safety Architecture | Reconciled Mass | CAD Parts | Unmodeled Fasteners (`cad_modeled: false`) | FMEA Cases | Hardware Schematic |
|---|---|---:|---:|---:|---:|---|
| **D01** | `dual_channel_24v_sto_rear_dock` | `68.5 kg` (Δ `+0.00`) | `39` | `5` schedules | `5` | [SVG](schematics/d01_safety_schematic.svg) / [`safety-wiring.json`](../machines/d01/safety-wiring.json) |
| **D02** | `dual_channel_24v_sto_underdeck_washdown` | `72.0 kg` (Δ `+0.00`) | `48` | `6` schedules | `5` | [SVG](schematics/d02_safety_schematic.svg) / [`safety-wiring.json`](../machines/d02/safety-wiring.json) |
| **D03** | `dual_channel_24v_sto_wall_foldaway` | `48.0 kg` (Δ `+0.00`) | `34` | `4` schedules | `5` | [SVG](schematics/d03_safety_schematic.svg) / [`safety-wiring.json`](../machines/d03/safety-wiring.json) |
| **D04** | `dual_channel_24v_sto_enclosed_pod` | `92.0 kg` (Δ `+0.00`) | `63` | `4` schedules | `5` | [SVG](schematics/d04_safety_schematic.svg) / [`safety-wiring.json`](../machines/d04/safety-wiring.json) |
| **D05** | `zero_electronics_pure_mechanical_interlock` | `52.0 kg` (Δ `+0.00`) | `38` | `5` schedules | `5` | [SVG](schematics/d05_safety_schematic.svg) / [`safety-wiring.json`](../machines/d05/safety-wiring.json) |
| **D06** | `industrial_240v_sto_commercial_tunnel` | `165.0 kg` (Δ `+0.00`) | `44` | `4` schedules | `5` | [SVG](schematics/d06_safety_schematic.svg) / [`safety-wiring.json`](../machines/d06/safety-wiring.json) |

## 2. Flagship Contrast: `D02` Hardware-STO vs. `D05` Zero-Electronics Mechanical Interlock

### `D02` Under-Deck Washdown Belt (Automated Tier A Flagship)
![D02 Safety Schematic](schematics/d02_safety_schematic.svg)

### `D05` Zero-Electronics Passive Gravity-Slat Unit (0 W Track 2 Champion)
![D05 Safety Schematic](schematics/d05_safety_schematic.svg)

## 3. Canine Test Protocol Traceability (`CTP-01`–`CTP-06` — All `unmeasured`)

| Test ID | Protocol Focus | Hardware Status |
|---|---|---|
| **CTP-01** | Occupancy Interlock Zero-Motion Proof (STO relay / mechanical weight latch) | `unmeasured` |
| **CTP-02** | Paw/Tail Pinch & Slat-Gap (`<= 3.5 mm`) Probe Clearance | `unmeasured` |
| **CTP-03** | Mains Power-Loss Safe-Stop / Torsion-Spring Fail-Closed Proof | `unmeasured` |
| **CTP-04** | `40 °C` Mechanical Thermal Cutoff & Splash/Liquid Containment Proof | `unmeasured` |
| **CTP-05** | Negative-Pressure Carbon Airflow / Passive Siphon Odor Seal Proof | `unmeasured` |
| **CTP-06** | `1.5×` Max Dog Load Tip/Slide & Wall-Anchor Structural Proof | `unmeasured` |

## 4. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.sub_bom --check
PYTHONPATH=src python3 -m dog_machines.safety_wiring --check
```
