# D03 Wall-Mount Fold-Away Apartment Station — Bench-Prototype Engineering Package

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All 1D tolerance stack-ups, canine dynamic load calculations, shaft/bearing life screenings, fastener joint torque schedules, airflow/carbon estimates, and `CTP-01`–`CTP-06` test protocols below are **agent-run analytical studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). None of these parts have been fabricated or tested with live dogs.

Generated from [`machines/d03/bench-prototype-pack.json`](../machines/d03/bench-prototype-pack.json) via zero-dependency `PYTHONPATH=src python3 -m dog_machines.bench_pack --check`.

---

## 1. Architecture & Reconciled Summary

- **Track Role:** Track 1 Compact Apartment Wall-Mount Champion (Tier A, <= 26 kg)
- **Reconciled Mass & Envelope:** **`60.5 kg`** (`0.00 kg` overhead moving mass), deployed footprint `1280 × 660 × 1280 mm`
- **Linked Engineering Artifacts:** [`sub-bom.json`](../machines/d03/sub-bom.json) (`63` CAD parts), [`dxf-pack.json`](../machines/d03/dxf-pack.json) (`8` CNC/laser plates), [`safety-wiring.json`](../machines/d03/safety-wiring.json) (`10` FMEAs, `6` CTPs), [`d03_cut_and_fastener_schedule.csv`](../fabrication/d03/d03_cut_and_fastener_schedule.csv)

## 2. Critical 1D Tolerance Stack-Up Analysis (Worst-Case & 3-Sigma RSS)

| ID | Critical Fit / Clearance Loop | Nominal (mm) | WC Range (mm) | 3-Sigma RSS (mm) | Allowed (mm) | Status | Mitigation |
|---|---|---:|---:|---:|---|---|---|
| **TS-D03-01** | Compact Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit) | 3.100 | `[2.650, 3.550]` | `[2.840, 3.360]` | `[1.50, 4.00]` | **`pass`** | WC max 3.55 mm stays 0.45 mm below the 4.0 mm canine claw-pinch limit across all 34 compact slats. |
| **TS-D03-02** | Ø12 mm Hardened Deck Hinge Pivot Shaft in Flanged Bronze Bushing | 0.040 | `[0.015, 0.065]` | `[0.022, 0.058]` | `[0.005, 0.120]` | **`pass`** | Smooth running fit (+0.015..+0.065 mm WC) prevents binding during daily 88-deg fold/unfold cycles. |
| **TS-D03-03** | STOW1 Positive-Opening NC Switch Plunger Overtravel on Floor-Latch Seat | 2.800 | `[1.900, 3.700]` | `[2.280, 3.320]` | `[1.00, 4.50]` | **`pass`** | WC 1.90..3.70 mm positive overtravel guarantees STOW1 closes only when deck is fully floor-latched and opens immediately on lift. |
| **TS-D03-04** | French-Cleat M8 Wall-Stud Slot Alignment Across 16 in (406.4 mm) Stud Centers | 7.500 | `[3.500, 11.500]` | `[3.982, 11.018]` | `[1.00, 14.00]` | **`pass`** | 24 mm horizontal M8 slots absorb ±3.5 mm residential stud framing wander without eccentric side-loading lag bolts. |
| **TS-D03-05** | Upper Cabinet Ø204 mm Intake Port to Ø190 mm 40 CFM Impeller Tip Clearance | 7.000 | `[6.050, 7.950]` | `[6.441, 7.559]` | `[3.00, 10.00]` | **`pass`** | 7.00 mm nominal radial clearance (6.05..7.95 mm WC) prevents rotor rub inside vertical cabinet scrubber bay. |
| **TS-D03-06** | Folded Deck to Swung-In Splash Wing Gap | 13.000 | `[7.400, 18.600]` | `[10.091, 15.909]` | `[4.00, +inf]` | **`pass`** | Both wings swing in between the cabinet and the folded deck, and the deck clears them by 13 mm (7.4 mm at worst). The cabinet is 280 mm deep. The folded machine is deeper: 642 mm at the deck rails and 757 mm over the deck's feet, against 1280 mm with the deck down. |
| **TS-D03-07** | Splash Wing Bottom Edge to Fixed Rail Gap (vs 4.0 mm Max Claw Limit) | 3.500 | `[3.000, 4.000]` | `[3.139, 3.861]` | `[1.50, 4.00]` | **`pass`** | Low enough to stop a claw, and still 1.5 mm above the grate and the hinge flap that the wing swings over. Further forward, a soft strip on the deck rail closes the gap instead. |

## 3. Canine Dynamic Load, Slat Bending, Shaft/Bearing & Tip-Stability Screening

Governing canine envelope: **`26.0 kg`** max dog (`255.0 N` static, **`509.9 N`** `2g` trot impact, **`637.4 N`** `2.5×` structural proof, **`39.0 kg`** `CTP-06` static tip load).

### 3a. Walking Slat & Relief-Grate Bending Support Screening (`hardware_status: unmeasured`)

| Option | Clear Span (mm) | Governing Load (N) | Bending Stress (MPa) | Yield (MPa) | Analytical SF | Midspan Sag (mm) | Verdict | Rationale |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `unsupported_thin_10mm_birch_464mm` | 464.0 | 280.5 | 55.77 | 45.0 | **`0.81x`** | 23.545 | **`REJECTED`** | Single-paw 2g trot impact (280.5 N) over unsupported 464 mm span drives bending stress above birch endurance margin (SF < 0.85). |
| `pom_edge_tracks_plus_center_spine_220mm` | 220.0 | 280.5 | 13.49 | 60.0 | **`4.45x`** | 0.818 | **`RECOMMENDED`** | Compact 220 mm clear span holds bending stress below 14 MPa (SF > 4.4x) and midspan sag to 0.82 mm (< 1.0 mm) for <= 26 kg small/medium dogs. |
| `bare_grate_bars` | 412.0 | 153.0 | 1050.49 | 215.0 | **`0.20x`** | 51.328 | **`REJECTED`** | One paw would bend a bar for good. |
| `grate_bars_on_6_tray_ribs` | 61.1 | 153.0 | 155.90 | 215.0 | **`1.38x`** | 0.168 | **`RECOMMENDED`** | 6 ribs across the tray's window hold every bar up. The sum treats each length as cut at the ribs, which overstates the stress. |
| `tray_rib` | 172.0 | 153.0 | 137.05 | 215.0 | **`1.57x`** | 0.292 | **`RECOMMENDED`** | A rib carries the whole paw when it stands right on it. |

### 3b. Drum Shaft, ISO 281 Bearing Life & Tip Stability

- **Drum Shaft (`304 Stainless Steel (Ø15 mm passive drum shaft)`, `Ø15.0 mm`, `22.0 mm` overhang):** per-bearing radial load `217.5 N`, peak bending stress `14.44 MPa` (**`14.89x`** yield SF).
- **Drum Bearings (`6202-2RS ABEC-5 sealed deep-groove (C = 7650 N)`, $C = 7650\text{ N}$):** on `Ø68 mm` drum at `393.2 RPM` with `1.5×` canine trot shock factor (`P = 326.2 N`), analytical ISO 281 life **$L_{10h} = 546,565\text{ hr}$** (`hardware_status: unmeasured`; washdown sealing/corrosion dominates service intervals).
- **Lateral Tip Stability (`CTP-06`):** `580 mm` foot stance gives `246.0 N·m` restoring moment and **`346.5 N`** freestanding tip threshold at `710 mm` shoulder height (**`4.53x`** vs `76.5 N` lateral dog lean; anchoring: `wall_stud_french_cleat_rails_with_pull_type_lift_springs`).

## 4. Drive, Safety Cutoff / Thermal & Odor Containment Screening

- **Wall-Stud French-Cleat Anchoring (`406.4 mm` / `16 in` OC) & Damped Fold Kinematics (`STRUT1`):** `8× M8×75` structural lag bolts across two `16 in` wood studs carry `975.8 N` vertical proof shear and `996.3 N` upper-cleat overturning tension (**`7.4x`** analytical pullout SF). Twin `300 N` pull-type gas springs above the deck lift with `86.0 N·m` against the deck's `75.2 N·m`, so an unlatched deck folds itself in about `10 s`. It is fastest, at **`35.3 deg/s`** (`<= 45 deg/s`), just before two rubber buffers stop it upright. Lowering it takes up to `62 N` at the front edge. One spring alone still holds it up from `57 deg`. The `50 mm/s` rod speed and the deck's centre of mass are assumptions to check on the bench.
- **24 V 8 A SELV Power Budget & Hardware STO:** 5 W standby + 19 W 40 CFM blower + 115 W compact mist-rinse/heater peak = 139.0 W (72.4% of 24 V 8 A IEC Class II SELV PSU). Dual-channel `OCC1` + `STOW1` drop `KSAFE1`, and `PAW1` drops `KEST1` ahead of it, each in `<= 25 ms`; series mechanical `TFUSE1` trips at **`40 °C`**.
- **Anchoring & Supply Architecture Screening:**
  - **`drywall_toggle_anchors_only` (`REJECTED`):** Hollow-wall drywall anchors cannot safely carry 996 N upper-cleat overturning tension during 39 kg proof loading; wood-stud French-cleat lag mounting is mandatory.
  - **`dual_16in_stud_french_cleats_plus_192w_selv` (`RECOMMENDED`):** 8x M8x75 lag bolts across two 406.4 mm (16 in) wood studs (critical 4 upper bolts: 7.4x pullout SF, 6.7x combined SF under zero-floor-leg cantilever check) + twin 300 N pull-type gas springs (35.3 deg/s full-stroke peak <= 45 deg/s) + 24 V 8 A IEC Class II SELV PSU with OCC1/STOW1 Hardware-STO and a KEST1 E-stop relay with manual reset.
- **Upper-Cabinet Vertical Carbon Tower (`40 CFM`, `1.4 kg` bed):**
  - `6` compact DXF relief slots (`0.0396 m²`) achieve **`0.477 m/s`** inward draw (`>= 0.25 m/s` target) and **`0.154 s` EBCT** (`>= 0.10 s` target; swap window `30-45 days (analytical VOC capacity estimate, unmeasured)`).

| Blower / Media Option | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |
|---|---:|---:|---|---|
| `unsealed_open_wall_vent_15cfm` | 0.179 | 0.411 | **`REJECTED`** | 15 CFM drops relief-grate capture velocity to 0.179 m/s (< 0.25 m/s odor capture threshold). |
| `40cfm_upper_cabinet_radial_tower_52mm_bed` | 0.477 | 0.154 | **`RECOMMENDED`** | 40 CFM radial impeller draws 0.477 m/s inward across the 6 compact relief slots with 0.154 s EBCT through 1.4 kg vertical carbon tower. |

## 5. Fastener Joint Schedule & Analytical Proof Margins (`hardware_status: unmeasured`)

| Joint ID | Location | Fastener Callout | Qty | Governing Load (N) | Per-Bolt Load (N) | Analytical Proof SF | Rec. Torque (N·m) | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| **FJ-D03-01** | Twin 6 mm 6061-T6 French cleats to 16 in (406.4 mm) wall studs (8x total; critical 4 upper bolts evaluated) | M8x75 structural wood-stud lag bolts + fender washers | 8 | 2218.7 | 277.3 | **`6.7x`** | 14.0 | `unmeasured` |
| **FJ-D03-02** | Hinged fold-deck side rails & Ø12 mm hardened pivot shaft gussets | M8x30 ISO 7380 A4-70 stainless + nyloc nuts | 4 | 637.4 | 159.3 | **`26.4x`** | 12.0 | `unmeasured` |
| **FJ-D03-03** | Twin 300 N pull-type gas spring ball-stud mounts | M8 hardened 13 mm ball studs + A4 flanged locknuts | 4 | 1489.5 | 372.4 | **`10.2x`** | 10.0 | `unmeasured` |
| **FJ-D03-04** | 18 mm sealed Baltic birch wall cabinet carcass & upper carbon tower | M6x20 ISO 7380 A4-70 + brass threaded wood inserts | 8 | 480.0 | 60.0 | **`30.0x`** | 5.5 | `unmeasured` |
| **FJ-D03-05** | Splash-wing piano hinges, 8 screws per leaf, through the 6 mm panels (sized for the worst screw: 123 N in a 280 N shove on one wing) | M4x16 ISO 7380 A4-70 into rivet nuts in the posts and a 3 mm backing strip on the wings | 32 | 3932.4 | 122.9 | **`6.8x`** | 1.5 | `unmeasured` |
| **FJ-D03-06** | Splash-pane frame posts, 70 mm down in slots in the fixed rails, two cross-bolts each (sized for the lower bolt: the same shove on one post, with no help from the top rail) | M8x60 ISO 4014 A4-70 + washers + nyloc nuts | 4 | 5802.0 | 1450.5 | **`5.5x`** | 12.0 | `unmeasured` |
| **FJ-D03-07** | Angles under the deck switches, two bolts each (sized for 2.5x the heaviest dog on one corner. The angle itself bends at 3162 N) | M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts | 16 | 5099.5 | 318.7 | **`11.0x`** | 4.5 | `unmeasured` |

## 6. Rev C CAD & DXF Redline Closures (Still `manufacturing_release: false` / `unmeasured`)

| Redline ID | Status | Rev C Closure Summary | Updated Artifact |
|---|---|---|---|
| **RL-D03-01** | `closed_in_rev_c_cad_and_dxf` | Parametric 406.4 mm (16 in) stud-slotted 6 mm 6061-T6 French cleats and 18 mm wall cabinet side panels compiled in d03_plates.scad. | `cad/dxf/d03_plates.scad` |
| **RL-D03-02** | `closed_in_rev_c_cad_and_dxf` | Hinged 726 mm fold-deck side rail (Ø12 mm hinge bore 28 mm from rear edge -> X=-58, Z=152 mm) aligned 1:1 with 3D fold pivot and outboard Y=+/-320 mm lift-spring pins. Rear end rounded to R36 so it turns past the fixed rails. The roller bores at X=22 and X=562 mm are in d03_belt_side_plate.dxf and match the 3D model. | `cad/machines/d03_wallmount_foldaway.scad` |
| **RL-D03-03** | `closed_in_rev_c_cad_and_dxf` | 4 single-body desktop-FDM prototype parts (Ø190 mm 40 CFM impeller, STOW1 cam bracket, compact mist manifold, floor-latch detent) verified Z=0 with 0 degenerate tris. | `cad/printables/d03_printables.scad` |

## 7. Linked Hardware Safety Chain (`D03`, Zero-Software Cutoff)

Vector schematic: [`docs/schematics/d03_safety_schematic.svg`](schematics/d03_safety_schematic.svg) · Bench qualification fixtures: [`docs/CTP_BENCH_TEST_RIG.md`](CTP_BENCH_TEST_RIG.md).

```mermaid
flowchart LR
    PSU1["PSU1: GFCI + IEC Class II PSU"]
    OCC1["OCC1: Dual-NC Deck Switches"]
    PAW1["PAW1: Roller Apron & E-Stop"]
    KSAFE1["KSAFE1: Force-Guided STO Relay"]
    KEST1["KEST1: E-Stop Relay, Manual Start"]
    RST1["RST1: Press-and-Release Reset"]
    STOW1["STOW1: Deck Fold-Stow NC/NO Switch"]
    TFUSE1["TFUSE1: 40 C Thermal Cutoff"]
    GATE_M["GATE_M: Compact Drum Gearmotor"]
    MIST_V["MIST_V: Compact Mist-Rinse Valve"]
    FAN1["FAN1: Carbon Plenum Blower"]
    STRUT1["STRUT1: Lift Springs + Floor Latch"]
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
    STOW1 -->|"Damped Fold & Latch"| STRUT1
    MCU1 -->|"Non-Safety Enable"| GATE_M
    MCU1 -->|"Non-Safety Enable"| MIST_V
    MCU1 -->|"Command Sense 1"| KCMD1
    MCU1 -->|"Command Sense 2"| KCMD2
    KCMD1 -->|"KCMD1 Blocks Start"| KSAFE1
    KCMD2 -->|"KCMD2 Blocks Start"| KSAFE1
    RST1 -->|"Manual Reset"| KEST1
    KEST1 -->|"Feed After E-Stop"| KSAFE1
    STOW1 -->|"Deck Folded Cut"| KSAFE1
    TEMP1 -->|"Heater Temperature"| MCU1
    MCU1 -->|"Fault Light On"| LED1
    KEST1 -->|"E-Stop Reset (NO/NC)"| MCU1
    KSAFE1 -->|"Loads Powered (NO/NC)"| MCU1
    STOW1 -->|"Deck Down (NC/NO)"| MCU1
    KCMD1 -->|"KCMD1 EDM (NO)"| MCU1
    KCMD2 -->|"KCMD2 EDM (NO)"| MCU1
    KSAFE1 -->|"STO-Gated Power"| GATE_M
    TFUSE1 -->|"STO-Gated Power"| MIST_V
```

## 8. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.bench_pack --check
PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py -v
```
