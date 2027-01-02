# D02 Under-Deck Washdown Belt (Home Flagship) — Bench-Prototype Engineering Package

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All 1D tolerance stack-ups, canine dynamic load calculations, shaft/bearing life screenings, fastener joint torque schedules, airflow/carbon estimates, and `CTP-01`–`CTP-06` test protocols below are **agent-run analytical studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). None of these parts have been fabricated or tested with live dogs.

Generated from [`machines/d02/bench-prototype-pack.json`](../machines/d02/bench-prototype-pack.json) via zero-dependency `PYTHONPATH=src python3 -m dog_machines.bench_pack --check`.

---

## 1. Architecture & Reconciled Summary

- **Track Role:** Track 1 Automated Home Flagship (Tier B)
- **Reconciled Mass & Envelope:** **`96.9 kg`** (`0.00 kg` overhead moving mass), deployed footprint `1380 × 720 × 920 mm`
- **Linked Engineering Artifacts:** [`sub-bom.json`](../machines/d02/sub-bom.json) (`84` CAD parts), [`dxf-pack.json`](../machines/d02/dxf-pack.json) (`7` CNC/laser plates), [`safety-wiring.json`](../machines/d02/safety-wiring.json) (`14` FMEAs, `6` CTPs), [`d02_cut_and_fastener_schedule.csv`](../fabrication/d02/d02_cut_and_fastener_schedule.csv)

## 2. Critical 1D Tolerance Stack-Up Analysis (Worst-Case & 3-Sigma RSS)

| ID | Critical Fit / Clearance Loop | Nominal (mm) | WC Range (mm) | 3-Sigma RSS (mm) | Allowed (mm) | Status | Mitigation |
|---|---|---:|---:|---:|---|---|---|
| **TS-D02-01** | Perforated Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit) | 3.000 | `[2.550, 3.450]` | `[2.740, 3.260]` | `[1.50, 4.00]` | **`pass`** | WC max 3.45 mm stays 0.55 mm below the 4.0 mm canine toe/claw pinch limit while maintaining urine drainage. |
| **TS-D02-02** | 6204-2RS Bearing OD in 6 mm 6061-T6 Belt Side Plate Unilateral ISO 286 H7 Bore | 0.018 | `[0.000, 0.036]` | `[0.004, 0.032]` | `[0.000, 0.050]` | **`pass`** | True unilateral H7 slip fit (0.000..+0.036 mm WC, zero unintended press-interference) retained axially by external stainless circlips. |
| **TS-D02-03** | Under-Deck Silicone Scraper Lip Preload Against Belt Return Slats (Z = 167 mm) | 1.200 | `[0.550, 1.850]` | `[0.797, 1.603]` | `[0.30, 2.50]` | **`pass`** | 1.20 mm nominal wiper interference (0.55..1.85 mm WC) wipes solid waste cleanly into hopper without stalling 24 V drive. |
| **TS-D02-04** | Slide-Out Waste Drawer (80 mm Production Body) Clearance in 84 mm Side Chassis Bay | 2.000 | `[1.300, 2.700]` | `[1.558, 2.442]` | `[0.80, 4.00]` | **`pass`** | 2.00 mm nominal top/bottom clearance (1.30..2.70 mm WC) prevents binding while perimeter EPDM lip gasket seals sump negative pressure. |
| **TS-D02-05** | Rear Carbon Baffle Ø188 mm Port to Ø176 mm Radial Impeller Tip Clearance | 6.000 | `[5.100, 6.900]` | `[5.476, 6.524]` | `[3.00, 9.00]` | **`pass`** | 6.00 mm nominal radial clearance (5.10..6.90 mm WC) eliminates impeller rub while preserving 55 CFM shroud efficiency. |
| **TS-D02-06** | Residential 760 mm Doorway Pass-Through Width Margin | 31.000 | `[25.000, 37.000]` | `[27.258, 34.742]` | `[15.00, +inf]` | **`pass`** | 31.0 mm nominal (25.0 mm WC min) margin confirms unobstructed single-unit roll-through without frame disassembly. |

## 3. Canine Dynamic Load, Slat Bending, Shaft/Bearing & Tip-Stability Screening

Governing canine envelope: **`45.0 kg`** max dog (`441.3 N` static, **`882.6 N`** `2g` trot impact, **`1103.2 N`** `2.5×` structural proof, **`67.5 kg`** `CTP-06` static tip load).

### 3a. Walking Slat Bending Support Screening (`hardware_status: unmeasured`)

| Option | Clear Span (mm) | Governing Load (N) | Bending Stress (MPa) | Yield (MPa) | Analytical SF | Midspan Sag (mm) | Verdict | Rationale |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `unsupported_560mm_pom_slat` | 560.0 | 353.0 | 72.04 | 65.0 | **`0.90x`** | 96.054 | **`REJECTED`** | Bending stress (72.0 MPa) exceeds POM-C yield (65.0 MPa, SF=0.90x) with 96.1 mm elastic midspan sag; unsafe without under-belt support. |
| `twin_stainless_underbelt_rails_186mm` | 186.7 | 264.8 | 18.02 | 65.0 | **`3.61x`** | 2.670 | **`RECOMMENDED`** | Splits deck into 3 short spans; reduces POM-C stress to 18.0 MPa (SF=3.61x) and midspan deflection to 2.67 mm while keeping sump open underneath. |

### 3b. Drum Shaft, ISO 281 Bearing Life & Tip Stability

- **Drum Shaft (`304 stainless steel`, `Ø20.0 mm`, `55.0 mm` overhang):** per-bearing radial load `380.6 N`, peak bending stress `26.66 MPa` (**`8.07x`** yield SF).
- **Drum Bearings (`6204-2RS waterproof stainless`, $C = 12800\text{ N}$):** on `Ø72 mm` drum at `477.5 RPM` with `1.5×` canine trot shock factor (`P = 571.0 N`), analytical ISO 281 life **$L_{10h} = 393,267\text{ hr}$** (`hardware_status: unmeasured`; washdown sealing/corrosion dominates service intervals).
- **Lateral Tip Stability (`CTP-06`):** `636 mm` foot stance gives `442.5 N·m` restoring moment and **`526.8 N`** freestanding tip threshold at `840 mm` shoulder height (**`3.98x`** vs `132.4 N` lateral dog lean; anchoring: `antislip_leveling_feet_and_rear_wall_antitip_brackets`).

## 4. Drive, Safety Cutoff / Thermal & Odor Containment Screening

- **24 V SELV Drive, Power Budget & Hardware STO Stopping Budget:** Walk (203.2 W) and unoccupied wash/rinse (255.0 W: 45 W index + 30 W brake release + 28 W blower + 140 W rinse heater + 12 W solenoid) are mutually exclusive, because the walk key that enables KWALK1 opens KSAFE1. This keeps peak load <= 288 W (89% of 24 V 12 A IEC Class II SELV PSU). At `0.45 m/s` wash-index speed, `25 ms` `KSAFE1` drop + `31 ms` brake grip + `8.0 N·m` spring brake yields **`37.1 mm`** analytical stopping distance (`307.2 mm` smooth `~0.8g` decel from `1.8 m/s` max trot); series mechanical thermal fuse at **`40 °C`**.
- **Slowest Brake Allowed:** The wash stop stays inside its `50.0 mm` limit if `SPR_BRK` grips within `59 ms`. The trot stop has no limit of its own. `CTP-03` holds it to the `307.2 mm` estimate above.
- **Power Supply Architecture Screening:**
  - **`unisolated_120v_mains_direct_actuators` (`REJECTED`):** Direct 120 V AC motor/heater wiring near wet canine washdown sump introduces lethal shock risk if a splash seal degrades.
  - **`gfci_plus_iec_class2_24v_12a_selv_psu` (`RECOMMENDED`):** Upstream residential GFCI + 5 A fuse + IEC Class II double-insulated 24 V DC 12 A (288 W) SELV supply (UL 62368-1 ES1, with separate < 100 VA UL Class 2 / LPS 5 V logic rail) keeps all deck/sump wiring safely below 25 V DC.
- **Negative-Pressure Odor Capture & Activated-Carbon Breakthrough (`55 CFM`, `1.8 kg` bed):**
  - Sealed sump (`0.1633 m³`) turns over at **`572.2 ACH`**; baffling forward slats cuts DXF open deck area from `0.1954 m²` to **`0.0559 m²`**, achieving **`0.464 m/s`** inward relief-slot capture velocity (`>= 0.25 m/s` target).
  - Pelletized bed (`340 × 220 × 48 mm`) achieves **`0.138 s` EBCT** (`>= 0.10 s` target; swap window `30-45 days (analytical VOC capacity estimate, unmeasured)`).

| Blower / Baffle / Carbon Option | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |
|---|---:|---:|---|---|
| `unbaffled_full_deck_55_cfm` | 0.133 | 0.138 | **`REJECTED`** | The 29 slats on top of the deck expose 0.1954 m^2; unbaffled 55 CFM drops inward draw to 0.133 m/s (< 0.25 m/s capture minimum). Under-deck forward-zone suction baffle is mandatory. |
| `15_cfm_axial_fan_low_static` | 0.127 | 0.507 | **`REJECTED`** | Even with a baffled relief zone, 15 CFM yields only 0.127 m/s face velocity (< 0.25 m/s) and axial fans stall against pelletized carbon static pressure. |
| `5mm_carbon_foam_sheet_at_55_cfm` | 0.464 | 0.014 | **`REJECTED`** | Empty-bed contact time (0.014 s) is 7x below the 0.10 s VOC canister minimum, causing immediate ammonia/mercaptan breakthrough. |
| `55_cfm_radial_blower_baffled_rear_zone_and_48mm_bed` | 0.464 | 0.138 | **`RECOMMENDED`** | Under-deck suction baffle focuses 55 CFM through 8 rear relief slats (0.0559 m^2) for 0.464 m/s inward capture draw (572 ACH sump) and 0.138 s EBCT across 1.8 kg pelletized carbon. |

## 5. Fastener Joint Schedule & Analytical Proof Margins (`hardware_status: unmeasured`)

| Joint ID | Location | Fastener Callout | Qty | Governing Load (N) | Per-Bolt Load (N) | Analytical Proof SF | Rec. Torque (N·m) | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| **FJ-D02-01** | 6 mm 6061-T6 side chassis skirts to sloped 304 SS sump pan & cross-ties | M6x20 ISO 7380 A4-70 stainless + serrated flanged locknuts | 20 | 1103.2 | 55.2 | **`76.1x`** | 6.5 | `unmeasured` |
| **FJ-D02-02** | Perimeter 28 mm vertical stanchions & upper guard rails to side chassis | M6x20 ISO 7380 A4-70 stainless + A4 fender washers | 16 | 500.0 | 31.2 | **`153.6x`** | 6.0 | `unmeasured` |
| **FJ-D02-03** | Stepped 6 mm polycarbonate splash guards to stanchions & drip curb | M6x20 ISO 7380 A4-70 + EPDM bonded sealing washers | 16 | 350.0 | 21.9 | **`64.0x`** | 2.8 | `unmeasured` |
| **FJ-D02-04** | Under-deck stainless scraper bar & silicone lip clamping strip | M5x14 ISO 7380 A4-70 stainless + nyloc nuts | 8 | 280.0 | 35.0 | **`88.6x`** | 3.5 | `unmeasured` |
| **FJ-D02-05** | ASTM-F2057 rear wall anti-tip stainless brackets to chassis & wall studs | M8x60 A4-70 structural stud/masonry anchors + M6 chassis bolts | 4 | 662.0 | 165.5 | **`15.7x`** | 12.0 | `unmeasured` |
| **FJ-D02-06** | Angles under the deck switches, two bolts each (sized for 2.5x the heaviest dog on one corner. The angle itself bends at 1807 N) | M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts | 8 | 4413.0 | 551.6 | **`6.3x`** | 4.5 | `unmeasured` |

## 6. Rev C CAD & DXF Redline Closures (Still `manufacturing_release: false` / `unmeasured`)

| Redline ID | Status | Rev C Closure Summary | Updated Artifact |
|---|---|---|---|
| **RL-D02-01** | `closed_in_rev_b_cad_and_dxf` | Twin 304 SS / UHMW under-belt glide rails (186.7 mm clear span at Y=+/-93.35 mm, Z=226..245 mm) added to d02_frame(). | `cad/machines/d02_underdeck_washdown.scad` |
| **RL-D02-02** | `closed_in_rev_b_cad_and_dxf` | Under-deck 4 mm stainless forward suction baffle (X=-120..+555 mm, Z=222..226 mm) added to d02_frame(). | `cad/machines/d02_underdeck_washdown.scad` |
| **RL-D02-03** | `closed_in_rev_b_cad_and_dxf` | Ø47 mm drum bores reconciled to exact 1118.0 mm spacing (X=-494, +624; Z=217), now in d02_belt_side_plate.dxf, and d02_waste_drawer shrunk to 80 mm height. | `cad/dxf/d02_plates.scad` |

## 7. Linked Hardware Safety Chain (`D02`, Zero-Software Cutoff)

Vector schematic: [`docs/schematics/d02_safety_schematic.svg`](schematics/d02_safety_schematic.svg) · Bench qualification fixtures: [`docs/CTP_BENCH_TEST_RIG.md`](CTP_BENCH_TEST_RIG.md).

```mermaid
flowchart LR
    PSU1["PSU1: GFCI + IEC Class II PSU"]
    OCC1["OCC1: Dual-NC Deck Switches"]
    PAW1["PAW1: Paw/Tail Apron & E-Stop"]
    KSAFE1["KSAFE1: Force-Guided STO Relay"]
    KEST1["KEST1: E-Stop Relay, Manual Start"]
    RST1["RST1: Press-and-Release Reset"]
    WKEY1["WKEY1: Tethered Walk Key"]
    KWALK1["KWALK1: Walk-Mode Belt Relay"]
    TFUSE1["TFUSE1: 40 C Thermal Cutoff"]
    BELT_M["BELT_M: Soft-Start Belt Motor"]
    SCRP_M["SCRP_M: Under-Deck Scraper Actuator"]
    WASH_V["WASH_V: Under-Deck Rinse & Air-Knife"]
    FAN1["FAN1: Carbon Plenum Blower"]
    SPR_BRK["SPR_BRK: Zero-Power Spring Brake"]
    MCU1["MCU1: Non-Safety Cycle MCU"]
    KCMD1["KCMD1: Command-Off Relay 1 (FG)"]
    KCMD2["KCMD2: Command-Off Relay 2 (FG)"]
    TEMP1["TEMP1: Heater Thermistor"]
    DP1["DP1: Filter Pressure Switch"]
    DIAL1["DIAL1: Walk Speed Dial"]
    LED1["LED1: Fault Light"]
    PSU1 -->|"Isolated DC Bus"| KEST1
    OCC1 -->|"Dual-NC Occupied Cut"| KSAFE1
    PAW1 -->|"Series Hardware Trip"| KEST1
    KSAFE1 -->|"Switched Wash Rail"| TFUSE1
    PSU1 -->|"Dedicated Odor Rail"| FAN1
    BELT_M -->|"Zero-Power Brake"| SPR_BRK
    MCU1 -->|"Non-Safety Enable"| BELT_M
    MCU1 -->|"Non-Safety Enable"| SCRP_M
    MCU1 -->|"Non-Safety Enable"| WASH_V
    MCU1 -->|"Command Sense 1"| KCMD1
    MCU1 -->|"Command Sense 2"| KCMD2
    KCMD1 -->|"KCMD1 Blocks Start"| KSAFE1
    KCMD2 -->|"KCMD2 Blocks Start"| KSAFE1
    RST1 -->|"Manual Reset"| KEST1
    KEST1 -->|"Feed After E-Stop"| KSAFE1
    WKEY1 -->|"Key In: Wash Cut"| KSAFE1
    WKEY1 -->|"Key Out: Belt Cut"| KWALK1
    KEST1 -->|"Feed After E-Stop"| KWALK1
    KCMD1 -->|"KCMD1 Blocks Walk"| KWALK1
    KCMD2 -->|"KCMD2 Blocks Walk"| KWALK1
    KWALK1 -->|"Walk-Mode Power"| BELT_M
    KSAFE1 -->|"Brake Release"| SPR_BRK
    KWALK1 -->|"Walk-Mode Brake Release"| SPR_BRK
    BELT_M -->|"Released Only While Running"| SPR_BRK
    TEMP1 -->|"Heater Temperature"| MCU1
    FAN1 -->|"Fan Speed"| MCU1
    DP1 -->|"Filter Clogged"| MCU1
    DIAL1 -->|"Walk Speed"| MCU1
    MCU1 -->|"Fault Light On"| LED1
    KEST1 -->|"E-Stop Reset (NO/NC)"| MCU1
    KSAFE1 -->|"Loads Powered (NO/NC)"| MCU1
    KWALK1 -->|"Belt Powered (NO/NC)"| MCU1
    KCMD1 -->|"KCMD1 EDM (NO)"| MCU1
    KCMD2 -->|"KCMD2 EDM (NO)"| MCU1
    KSAFE1 -->|"STO-Gated Power"| BELT_M
    KSAFE1 -->|"STO-Gated Power"| SCRP_M
    TFUSE1 -->|"STO-Gated Power"| WASH_V
```

## 8. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.bench_pack --check
PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py -v
```
