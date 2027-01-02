# D01 Rear Potty-Dock Slat-Mill — Bench-Prototype Engineering Package

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All 1D tolerance stack-ups, canine dynamic load calculations, shaft/bearing life screenings, fastener joint torque schedules, airflow/carbon estimates, and `CTP-01`–`CTP-06` test protocols below are **agent-run analytical studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). None of these parts have been fabricated or tested with live dogs.

Generated from [`machines/d01/bench-prototype-pack.json`](../machines/d01/bench-prototype-pack.json) via zero-dependency `PYTHONPATH=src python3 -m dog_machines.bench_pack --check`.

---

## 1. Architecture & Reconciled Summary

- **Track Role:** Track 1 Dog-Paced Rear Potty-Dock Slat-Mill (Tier A, 45 kg cap)
- **Reconciled Mass & Envelope:** **`74.1 kg`** (`0.00 kg` overhead moving mass), deployed footprint `1520 × 700 × 960 mm`
- **Linked Engineering Artifacts:** [`sub-bom.json`](../machines/d01/sub-bom.json) (`64` CAD parts), [`dxf-pack.json`](../machines/d01/dxf-pack.json) (`8` CNC/laser plates), [`safety-wiring.json`](../machines/d01/safety-wiring.json) (`10` FMEAs, `6` CTPs), [`d01_cut_and_fastener_schedule.csv`](../fabrication/d01/d01_cut_and_fastener_schedule.csv)

## 2. Critical 1D Tolerance Stack-Up Analysis (Worst-Case & 3-Sigma RSS)

| ID | Critical Fit / Clearance Loop | Nominal (mm) | WC Range (mm) | 3-Sigma RSS (mm) | Allowed (mm) | Status | Mitigation |
|---|---|---:|---:|---:|---|---|---|
| **TS-D01-01** | Dog-Paced Elastomer Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit) | 3.500 | `[3.050, 3.950]` | `[3.240, 3.760]` | `[1.50, 4.00]` | **`pass`** | WC max 3.95 mm stays strictly below the 4.0 mm canine toe/claw pinch ceiling across all 42 continuous-loop slats. |
| **TS-D01-02** | 6202-2RS Bearing OD in 6 mm 6061-T6 Belt Side Plate Unilateral ISO 286 H7 Bore | 0.018 | `[0.000, 0.036]` | `[0.004, 0.032]` | `[0.000, 0.050]` | **`pass`** | True unilateral H7 slip fit (0.000..+0.036 mm WC, zero unintended interference) in the belt side plates' drum bores, 772 mm apart, and the chassis plates' rear rotary drum bore. |
| **TS-D01-03** | Spring-Closed Rotary Odor Drum 6 mm Shore-50A EPDM Lip-Seal Compression | 2.200 | `[1.450, 2.950]` | `[1.659, 2.741]` | `[0.80, 3.60]` | **`pass`** | 2.20 mm nominal compression (36.7%; 1.45..2.95 mm WC) seals odor chamber reliably while letting torsion springs snap shut <= 0.50 s. |
| **TS-D01-04** | Rear Carbon Plenum Ø180 mm Port to Ø168 mm 45 CFM Radial Impeller Tip Clearance | 6.000 | `[5.100, 6.900]` | `[5.466, 6.534]` | `[2.00, 8.50]` | **`pass`** | 6.00 mm nominal radial clearance (5.10..6.90 mm WC) eliminates impeller shroud rub while preserving 45 CFM suction. |
| **TS-D01-05** | Rear Twist-Bagger & Urine-Bottle Waste Drawer Vertical Bay Clearance | 4.000 | `[2.900, 5.100]` | `[3.344, 4.656]` | `[1.50, 7.50]` | **`pass`** | 4.00 mm nominal vertical clearance (2.90..5.10 mm WC) prevents binding during tool-free side drawer extraction while preserving 6 mm clearance beneath the rotary drum. |
| **TS-D01-06** | Residential 760 mm Doorway Pass-Through Width Margin | 50.000 | `[43.000, 57.000]` | `[45.817, 54.183]` | `[15.00, +inf]` | **`pass`** | 50.0 mm nominal (43.0 mm WC min) doorway clearance lets D01 roll cleanly through standard 30 in residential interior doors. |

## 3. Canine Dynamic Load, Slat Bending, Shaft/Bearing & Tip-Stability Screening

Governing canine envelope: **`45.0 kg`** max dog (`441.3 N` static, **`882.6 N`** `2g` trot impact, **`1103.2 N`** `2.5×` structural proof, **`67.5 kg`** `CTP-06` static tip load).

### 3a. Walking Slat & Relief-Grate Bending Support Screening (`hardware_status: unmeasured`)

| Option | Clear Span (mm) | Governing Load (N) | Bending Stress (MPa) | Yield (MPa) | Analytical SF | Midspan Sag (mm) | Verdict | Rationale |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `unsupported_560mm_birch_slat` | 560.0 | 441.3 | 66.86 | 55.0 | **`0.82x`** | 26.475 | **`REJECTED`** | 45 kg canine 2g trot load over unsupported 560 mm span drives bending stress to 66.9 MPa (> 55.0 MPa birch allowable, SF=0.82x). |
| `twin_pom_curved_glide_rails_186_7mm` | 186.7 | 264.8 | 13.38 | 55.0 | **`4.11x`** | 0.589 | **`RECOMMENDED`** | Twin under-slat POM-C rails (modeled in Rev C d01_frame) reduce birch bending stress to 13.4 MPa (SF=4.11x) and midspan sag to 0.59 mm. |
| `bare_grate_bars` | 484.0 | 264.8 | 1186.60 | 215.0 | **`0.18x`** | 80.014 | **`REJECTED`** | One paw would bend a bar for good. |
| `grate_bars_on_6_tray_ribs` | 71.4 | 264.8 | 175.12 | 215.0 | **`1.23x`** | 0.257 | **`RECOMMENDED`** | 6 ribs across the tray's window hold every bar up. The sum treats each length as cut at the ribs, which overstates the stress. |
| `tray_rib` | 292.0 | 264.8 | 131.49 | 215.0 | **`1.64x`** | 0.461 | **`RECOMMENDED`** | A rib carries the whole paw when it stands right on it. |

### 3b. Drum Shaft, ISO 281 Bearing Life & Tip Stability

- **Drum Shaft (`304 stainless steel (Ø15 mm passive drum shaft)`, `Ø15.0 mm`, `24.0 mm` overhang):** per-bearing radial load `320.6 N`, peak bending stress `23.23 MPa` (**`9.26x`** yield SF).
- **Drum Bearings (`6202-2RS sealed deep-groove (C = 7650 N)`, $C = 7650\text{ N}$):** on `Ø68 mm` drum at `449.4 RPM` with `1.5×` canine trot shock factor (`P = 481.0 N`), analytical ISO 281 life **$L_{10h} = 149,230\text{ hr}$** (`hardware_status: unmeasured`; washdown sealing/corrosion dominates service intervals).
- **Lateral Tip Stability (`CTP-06`):** `616 mm` foot stance gives `359.7 N·m` restoring moment and **`449.7 N`** freestanding tip threshold at `800 mm` shoulder height (**`3.40x`** vs `132.4 N` lateral dog lean; anchoring: `wide_rubber_leveling_feet_and_rear_wall_tether`).

## 4. Drive, Safety Cutoff / Thermal & Odor Containment Screening

- **24 V 10 A SELV Power Budget, Hardware STO & Passive `SPR_BRK`:** 6 W standby + 22 W 45 CFM blower + 155 W WASH_V (143 W rinse heater + 12 W NC solenoid) = 183.0 W peak (76.3% of 24 V 10 A IEC Class II SELV PSU); 38 W GATE_M runs sequentially. Dual-channel `OCC1` drops `KSAFE1`, and `PAW1` drops `KEST1` ahead of it, each in `<= 25 ms`; series mechanical `TFUSE1` trips at **`40 °C`**; on AC loss, `SPR_BRK` torsion springs seal the rotary odor drum in **`0.35 s`** (`<= 0.50 s`) while passive magnetic drag smoothly stops the dog-paced slat deck (`0.28 s`).
- **Supply & Fail-Safe Architecture Screening:**
  - **`non_isolated_open_frame_psu_no_spring_gate` (`REJECTED`):** Lacks IEC Class II double insulation for wet rear potty-dock proximity and leaves rotary drum open on AC power loss.
  - **`iec_class_ii_24v_10a_selv_plus_spr_brk` (`RECOMMENDED`):** 24 V 10 A (240 W) IEC Class II SELV PSU with dual-channel OCC1->KSAFE1 STO (<= 25 ms), KEST1 E-stop relay with manual reset, series 40 C mechanical TFUSE1, torsion-spring drum seal (<= 0.50 s), and passive magnetic deck drag.
- **Rear Negative-Pressure Carbon Plenum (`45 CFM`, `1.2 kg` bed):**
  - `6` stainless DXF relief slots (`0.0695 m²`) achieve **`0.306 m/s`** inward capture draw (`>= 0.25 m/s` target) and **`0.142 s` EBCT** (`>= 0.10 s` target; swap window `30-45 days (analytical VOC capacity estimate, unmeasured)`).

| Blower / Media Option | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |
|---|---:|---:|---|---|
| `undersized_20cfm_axial_fan` | 0.136 | 0.320 | **`REJECTED`** | 20 CFM axial fan fails static pressure across 42 mm carbon bed and drops relief-grate capture velocity to 0.136 m/s (< 0.25 m/s target). |
| `45cfm_rear_radial_plenum_42mm_bed` | 0.306 | 0.142 | **`RECOMMENDED`** | 45 CFM Ø168 mm shrouded radial impeller draws 0.306 m/s inward across the 6 rear relief slots with 0.142 s EBCT through 1.2 kg carbon bed. |

## 5. Fastener Joint Schedule & Analytical Proof Margins (`hardware_status: unmeasured`)

| Joint ID | Location | Fastener Callout | Qty | Governing Load (N) | Per-Bolt Load (N) | Analytical Proof SF | Rec. Torque (N·m) | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| **FJ-D01-01** | 6 mm 6061-T6 side chassis rail plates to 3030 aluminum base frame & stanchions | M6x16 A4-70 stainless SHCS + 3030 T-nuts + serrated washers | 16 | 1103.2 | 69.0 | **`46.4x`** | 8.0 | `unmeasured` |
| **FJ-D01-02** | Rev C under-slat POM-C glide-rail transverse tie-bars & riser pedestals | M6x20 A4-70 stainless SHCS + threadlocker | 8 | 882.6 | 110.3 | **`23.6x`** | 8.0 | `unmeasured` |
| **FJ-D01-03** | 6202-2RS slat-mill drum & rotary-gate bearing retainers on belt side plates and side chassis plates | M6x25 A4-70 stainless SHCS + nyloc nuts | 8 | 882.6 | 110.3 | **`27.2x`** | 9.0 | `unmeasured` |
| **FJ-D01-04** | Rotary drum 24 V gearmotor & torsion-spring return bracket (SPR_BRK) | M5x16 ISO 4762 A4-70 socket cap screws | 6 | 420.0 | 70.0 | **`31.4x`** | 4.8 | `unmeasured` |
| **FJ-D01-05** | Rear 600 mm polycarbonate splash guards & wall anti-tip tether bracket | M6x20 A4-70 button-head screws + EPDM sealing washers | 12 | 360.0 | 30.0 | **`60.0x`** | 6.0 | `unmeasured` |
| **FJ-D01-06** | Angles under the deck switches, two bolts each (sized for 2.5x the heaviest dog on one corner. The angle itself bends at 2300 N) | M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts | 16 | 8826.0 | 551.6 | **`6.3x`** | 4.5 | `unmeasured` |

## 6. Rev C CAD & DXF Redline Closures (Still `manufacturing_release: false` / `unmeasured`)

| Redline ID | Status | Rev C Closure Summary | Updated Artifact |
|---|---|---|---|
| **RL-D01-01** | `closed_in_rev_c_cad_and_dxf` | Twin curved under-slat POM-C glide rails (186.7 mm clear span) + transverse tie-bars modeled in d01_frame(), lifting 45 kg 2g slat bending SF from 0.82x to 4.11x. | `cad/machines/d01_rear_dock_mill.scad` |
| **RL-D01-02** | `closed_in_rev_c_cad_and_dxf` | 8 CNC/laser DXF plates compiled in d01_plates.scad matching 772 mm 6202-2RS drum spacing, Ø180 mm plenum intake, and 6-slot stainless relief grate. | `cad/dxf/d01_plates.scad` |
| **RL-D01-03** | `closed_in_rev_c_cad_and_dxf` | 4 single-body Z=0 desktop-FDM prototype parts (Ø168 mm impeller, 15 N breakaway clip, slat shroud clip, twist-bagger funnel) compiled in d01_printables.scad. | `cad/printables/d01_printables.scad` |

## 7. Linked Hardware Safety Chain (`D01`, Zero-Software Cutoff)

Vector schematic: [`docs/schematics/d01_safety_schematic.svg`](schematics/d01_safety_schematic.svg) · Bench qualification fixtures: [`docs/CTP_BENCH_TEST_RIG.md`](CTP_BENCH_TEST_RIG.md).

```mermaid
flowchart LR
    PSU1["PSU1: GFCI + IEC Class II PSU"]
    OCC1["OCC1: Dual-NC Deck Switches"]
    PAW1["PAW1: Roller Apron & E-Stop"]
    KSAFE1["KSAFE1: Force-Guided STO Relay"]
    KEST1["KEST1: E-Stop Relay, Manual Start"]
    RST1["RST1: Press-and-Release Reset"]
    TFUSE1["TFUSE1: 40 C Thermal Cutoff"]
    GATE_M["GATE_M: Rotary Drum Gearmotor"]
    WASH_V["WASH_V: Under-Dock Rinse Valve"]
    FAN1["FAN1: Carbon Plenum Blower"]
    SPR_BRK["SPR_BRK: Spring Gate + Mag Brake"]
    MCU1["MCU1: Non-Safety Cycle MCU"]
    KCMD1["KCMD1: Command-Off Relay 1 (FG)"]
    KCMD2["KCMD2: Command-Off Relay 2 (FG)"]
    TEMP1["TEMP1: Heater Thermistor"]
    LED1["LED1: Fault Light"]
    PSU1 -->|"Isolated DC Bus"| KEST1
    OCC1 -->|"Dual-NC Occupied Cut"| KSAFE1
    PAW1 -->|"Series Hardware Trip"| KEST1
    KSAFE1 -->|"Switched Wash Rail"| TFUSE1
    PSU1 -->|"Dedicated Odor Rail"| FAN1
    GATE_M -->|"Fail-Safe Gate Hold"| SPR_BRK
    MCU1 -->|"Non-Safety Enable"| GATE_M
    MCU1 -->|"Non-Safety Enable"| WASH_V
    MCU1 -->|"Command Sense 1"| KCMD1
    MCU1 -->|"Command Sense 2"| KCMD2
    KCMD1 -->|"KCMD1 Blocks Start"| KSAFE1
    KCMD2 -->|"KCMD2 Blocks Start"| KSAFE1
    RST1 -->|"Manual Reset"| KEST1
    KEST1 -->|"Feed After E-Stop"| KSAFE1
    TEMP1 -->|"Heater Temperature"| MCU1
    FAN1 -->|"Fan Speed"| MCU1
    MCU1 -->|"Fault Light On"| LED1
    KEST1 -->|"E-Stop Reset (NO/NC)"| MCU1
    KSAFE1 -->|"Loads Powered (NO/NC)"| MCU1
    KCMD1 -->|"KCMD1 EDM (NO)"| MCU1
    KCMD2 -->|"KCMD2 EDM (NO)"| MCU1
    KSAFE1 -->|"STO-Gated Power"| GATE_M
    TFUSE1 -->|"STO-Gated Power"| WASH_V
```

## 8. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.bench_pack --check
PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py -v
```
