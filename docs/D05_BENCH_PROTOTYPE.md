# D05 Zero-Electronics Passive Gravity-Slat Unit — Bench-Prototype Engineering Package

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All 1D tolerance stack-ups, canine dynamic load calculations, shaft/bearing life screenings, fastener joint torque schedules, airflow/carbon estimates, and `CTP-01`–`CTP-06` test protocols below are **agent-run analytical studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). None of these parts have been fabricated or tested with live dogs.

Generated from [`machines/d05/bench-prototype-pack.json`](../machines/d05/bench-prototype-pack.json) via zero-dependency `PYTHONPATH=src python3 -m dog_machines.bench_pack --check`.

---

## 1. Architecture & Reconciled Summary

- **Track Role:** Track 2 Zero-Electronics Passive Champion (Tier A, 0 W)
- **Reconciled Mass & Envelope:** **`52.0 kg`** (`0.00 kg` overhead moving mass), deployed footprint `1480 × 680 × 900 mm`
- **Linked Engineering Artifacts:** [`sub-bom.json`](../machines/d05/sub-bom.json) (`38` CAD parts), [`dxf-pack.json`](../machines/d05/dxf-pack.json) (`6` CNC/laser plates), [`safety-wiring.json`](../machines/d05/safety-wiring.json) (`5` FMEAs, `6` CTPs), [`d05_cut_and_fastener_schedule.csv`](../fabrication/d05/d05_cut_and_fastener_schedule.csv)

## 2. Critical 1D Tolerance Stack-Up Analysis (Worst-Case & 3-Sigma RSS)

| ID | Critical Fit / Clearance Loop | Nominal (mm) | WC Range (mm) | 3-Sigma RSS (mm) | Allowed (mm) | Status | Mitigation |
|---|---|---:|---:|---:|---|---|---|
| **TS-D05-01** | Curved Elastomer Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit) | 3.500 | `[3.100, 3.900]` | `[3.265, 3.735]` | `[1.50, 4.00]` | **`pass`** | WC max 3.90 mm keeps curved walking deck strictly below the 4.0 mm canine claw-pinch ceiling. |
| **TS-D05-02** | 6202-2RS Bearing OD in Unilateral H7 Flanged Steel Sleeve (18 mm Birch Cheek) | 0.018 | `[0.000, 0.036]` | `[0.004, 0.032]` | `[0.000, 0.050]` | **`pass`** | Steel flanged bearing sleeve (counterbored in birch cheek) isolates 6202-2RS outer race from wood humidity shift (0.000..+0.036 mm WC). |
| **TS-D05-03** | C110 Copper Eddy-Current Flywheel Per-Side Air Gap in Dual Magnet Caliper | 2.000 | `[1.600, 2.400]` | `[1.766, 2.235]` | `[0.80, 3.50]` | **`pass`** | 2.00 mm nominal per-side air gap (1.60..2.40 mm WC) prevents magnet scrape while preserving smooth velocity-proportional drag. |
| **TS-D05-04** | 0 W POM-C Latch Cam Radial Overlap on Keyed Ø90 mm Pedal-Shaft Stop Collar | 9.000 | `[7.600, 10.400]` | `[8.184, 9.816]` | `[5.00, 14.00]` | **`pass`** | 7.60 mm WC minimum positive cam overlap on the keyed Ø90 mm steel stop collar guarantees physical foot-pedal lockout at r=45 mm without 5x bare-shaft leverage. |
| **TS-D05-05** | Spring-Closed Rotary Odor Drum 6 mm Shore-50A EPDM Lip-Seal Compression | 2.200 | `[1.450, 2.950]` | `[1.659, 2.741]` | `[0.80, 3.60]` | **`pass`** | 2.20 mm nominal compression (36.7%; 24%..49% WC) seals odor chamber reliably without preventing <= 0.5 s torsion-spring closure. |
| **TS-D05-06** | Residential 760 mm Doorway Pass-Through Width Margin | 68.000 | `[61.000, 75.000]` | `[63.817, 72.183]` | `[15.00, +inf]` | **`pass`** | 68.0 mm nominal (61.0 mm WC min) doorway clearance makes D05 the easiest full-dog unit to move between rooms. |

## 3. Canine Dynamic Load, Slat Bending, Shaft/Bearing & Tip-Stability Screening

Governing canine envelope: **`45.0 kg`** max dog (`441.3 N` static, **`882.6 N`** `2g` trot impact, **`1103.2 N`** `2.5×` structural proof, **`67.5 kg`** `CTP-06` static tip load).

### 3a. Walking Slat Bending Support Screening (`hardware_status: unmeasured`)

| Option | Clear Span (mm) | Governing Load (N) | Bending Stress (MPa) | Yield (MPa) | Analytical SF | Midspan Sag (mm) | Verdict | Rationale |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `unsupported_540mm_birch_slat` | 540.0 | 441.3 | 73.01 | 55.0 | **`0.75x`** | 26.881 | **`REJECTED`** | Birch ply bending stress (73.0 MPa) exceeds 55.0 MPa allowable bending strength (SF=0.75x); risks slat delamination. |
| `twin_pom_curved_glide_rails_180mm` | 180.0 | 264.8 | 14.60 | 55.0 | **`3.77x`** | 0.597 | **`RECOMMENDED`** | Cuts birch bending stress to 14.6 MPa (SF=3.77x) and midspan deflection to 0.60 mm while keeping slat rolling resistance quiet (~42 dBA). |

### 3b. Drum Shaft, ISO 281 Bearing Life & Tip Stability

- **Drum Shaft (`304 stainless steel`, `Ø15.0 mm`, `48.0 mm` overhang):** per-bearing radial load `340.6 N`, peak bending stress `49.35 MPa` (**`4.36x`** yield SF).
- **Drum Bearings (`6202-2RS low-noise ABEC-5`, $C = 7650\text{ N}$):** on `Ø96 mm` drum at `318.3 RPM` with `1.5×` canine trot shock factor (`P = 511.0 N`), analytical ISO 281 life **$L_{10h} = 175,706\text{ hr}$** (`hardware_status: unmeasured`; washdown sealing/corrosion dominates service intervals).
- **Lateral Tip Stability (`CTP-06`):** `600 mm` foot stance gives `285.4 N·m` restoring moment and **`361.2 N`** freestanding tip threshold at `790 mm` shoulder height (**`2.73x`** vs `132.4 N` lateral dog lean; anchoring: `gravity_antislip_feet_and_floor_levelers`).

## 4. Drive, Safety Cutoff / Thermal & Odor Containment Screening

- **0 W Copper Eddy-Current Brake Thermal Equilibrium (`CTP-06`):** `Ø190 × 6 mm` vented C110 copper flywheel (`0.0586 m²` net surface after 6 DXF cutouts) dissipating `45 W` brisk trot drag reaches **`42.2 °C`** (`h = 38 W/m²·K`, open-vented guard, `<= 45 °C`). Sensitivity band: `42.2 °C` (`45 W` vented) · `51.2 °C` (`65 W` heavy trot vented) · `64.7 °C` (`45 W` shrouded `h = 18`). 42.2 C assumes an open-vented flywheel guard (h=38 W/m^2K) at 45 W brisk trot; shrouded convection (h=18) reaches 64.6 C and 65 W heavy trot reaches 51.1 C, making ventilated mesh guarding and CTP-06 bench thermocouple verification mandatory.
- **0 W POM-C Mechanical Occupancy Latch Lockout (`CTP-01`):** Engaging a keyed `Ø90 mm` steel stop collar under `150 N` foot-pedal abuse force (`380.0 N` cam contact load), the `10 mm × 14 mm` POM-C hook neck achieves **`13.8x`** shear SF (`2.71 MPa`) and **`21.3x`** bearing SF (`4.22 MPa`).
- **Passive Drag Mechanism Screening:**
  - **`friction_felt_brake_pad` (`REJECTED`):** Dry friction pads exhibit stick-slip jerky start-up that spooks dogs, generate wear dust, and drift with indoor humidity.
  - **`c110_copper_6mm_eddy_current_flywheel` (`RECOMMENDED`):** Zero-contact magnetic eddy drag produces smooth velocity-proportional resistance (~42 dBA), zero wear, and stays ~42.2 C at 45 W in a vented guard (pending CTP-06 verification).
- **0 W Passive Odor Barrier (`0 CFM`, `0.9 kg` charcoal):**
  - Gravity urine U-trap siphon holds **`35.0 mm` water seal** (`343.2 Pa`) paired with `36.7%` EPDM rotary drum gasket compression.
  - Zero electrical draw means no active suction during the brief < 1.5 s manual foot-pedal dump; steady odor isolation relies on the spring-closed EPDM rotary trapdoor, 35 mm water-head urine U-trap siphon, and 0.9 kg passive charcoal chimney. (21-30 days (passive diffusion charcoal chimney estimate, unmeasured)).

## 5. Fastener Joint Schedule & Analytical Proof Margins (`hardware_status: unmeasured`)

| Joint ID | Location | Fastener Callout | Qty | Governing Load (N) | Per-Bolt Load (N) | Analytical Proof SF | Rec. Torque (N·m) | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| **FJ-D05-01** | 18 mm sealed Baltic birch side cheeks to floor crossbars & timber guide arch | M6x40 A4 stainless barrel bolts + brass M6 threaded wood inserts | 16 | 1103.2 | 69.0 | **`26.1x`** | 4.5 | `unmeasured` |
| **FJ-D05-02** | Flanged 6202-2RS steel bearing housings to 18 mm birch side cheeks | M5x25 A4 stainless bolts + oversized backing washers + nyloc nuts | 12 | 882.6 | 73.5 | **`21.8x`** | 3.5 | `unmeasured` |
| **FJ-D05-03** | C110 copper eddy-current flywheel disc to front roller hub flange | M5x16 ISO 4762 A4-70 socket cap screws + medium threadlocker | 4 | 400.0 | 100.0 | **`28.0x`** | 4.0 | `unmeasured` |
| **FJ-D05-04** | POM-C weight-interlock latch pivot & 6061 foot-pedal crank clevis | M6 hardened stainless shoulder bolt + flanged bronze sleeve bushing | 4 | 380.0 | 95.0 | **`15.8x`** | 4.2 | `unmeasured` |
| **FJ-D05-05** | Rear 590 mm polycarbonate splash guards & stainless grate alignment dowels | M6x25 A4 button-head screws + EPDM sealing washers + birch inserts | 12 | 320.0 | 26.7 | **`52.5x`** | 2.8 | `unmeasured` |

## 6. Rev C CAD & DXF Redline Closures (Still `manufacturing_release: false` / `unmeasured`)

| Redline ID | Status | Rev C Closure Summary | Updated Artifact |
|---|---|---|---|
| **RL-D05-01** | `closed_in_rev_b_cad_and_dxf` | Twin curved POM-C under-slat glide rails (180 mm clear span at Y=+/-90 mm) added to d05_frame(). | `cad/machines/d05_passive_gravity_slat.scad` |
| **RL-D05-02** | `closed_in_rev_b_cad_and_dxf` | Keyed Ø90 mm steel stop collar at Z=152 mm added to d05_potty_gate() and d05_weight_interlock_latch.dxf neck reinforced to 16 mm (>= 14 mm spec). | `cad/dxf/d05_plates.scad` |
| **RL-D05-03** | `closed_in_rev_b_cad_and_dxf` | d05_birch_side_cheek.dxf bearing bores enlarged to Ø42 mm for flanged H7 steel sleeves, rotary bore aligned to Y=+32 (Z=152 mm), stepped hub + ventilated mesh flywheel shroud + outboard foot treadle modeled within 680 mm width. | `cad/dxf/d05_plates.scad` |

## 7. Linked Hardware Safety Chain (`D05`, Zero-Software Cutoff)

Vector schematic: [`docs/schematics/d05_safety_schematic.svg`](schematics/d05_safety_schematic.svg) · Bench qualification fixtures: [`docs/CTP_BENCH_TEST_RIG.md`](CTP_BENCH_TEST_RIG.md).

```mermaid
flowchart LR
    PAW_DRV["PAW_DRV: Dog-Paced Curved Slat Deck"]
    EDDY1["EDDY1: Copper Eddy-Current Brake"]
    WT_SPR["WT_SPR: 25 N Deck-Weight Springs"]
    CAM_LCK["CAM_LCK: POM-C Mechanical Latch Cam"]
    PEDAL1["PEDAL1: Mechanical Foot-Pedal Crank"]
    DRUM1["DRUM1: Spring-Closed Rotary Drum"]
    CHAR1["CHAR1: 0.9 kg Charcoal Chimney"]
    PAW_DRV -->|"Passive Eddy Drag"| EDDY1
    PAW_DRV -->|"Dog Load Deflection"| WT_SPR
    WT_SPR -->|"Physical Latch Engage"| CAM_LCK
    CAM_LCK -->|"Blocks Pedal Shaft"| PEDAL1
    PEDAL1 -->|"Manual Dump Stroke"| DRUM1
    DRUM1 -->|"Sealed Drop & Vent"| CHAR1
```

## 8. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.bench_pack --check
PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py -v
```
