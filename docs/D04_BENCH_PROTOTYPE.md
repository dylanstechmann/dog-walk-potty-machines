# D04 Enclosed Carbon-Pod Walk & Relief Booth — Bench-Prototype Engineering Package

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All 1D tolerance stack-ups, canine dynamic load calculations, shaft/bearing life screenings, fastener joint torque schedules, airflow/carbon estimates, and `CTP-01`–`CTP-06` test protocols below are **agent-run analytical studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`). None of these parts have been fabricated or tested with live dogs.

Generated from [`machines/d04/bench-prototype-pack.json`](../machines/d04/bench-prototype-pack.json) via zero-dependency `PYTHONPATH=src python3 -m dog_machines.bench_pack --check`.

---

## 1. Architecture & Reconciled Summary

- **Track Role:** Track 1 Acoustic & HEPA Enclosed Carbon-Pod Booth (Tier B Conditional Home, 48 kg cap)
- **Reconciled Mass & Envelope:** **`119.8 kg`** (`1.15 kg` overhead moving mass), deployed footprint `1560 × 750 × 1280 mm`
- **Linked Engineering Artifacts:** [`sub-bom.json`](../machines/d04/sub-bom.json) (`66` CAD parts), [`dxf-pack.json`](../machines/d04/dxf-pack.json) (`8` CNC/laser plates), [`safety-wiring.json`](../machines/d04/safety-wiring.json) (`10` FMEAs, `6` CTPs), [`d04_cut_and_fastener_schedule.csv`](../fabrication/d04/d04_cut_and_fastener_schedule.csv)

## 2. Critical 1D Tolerance Stack-Up Analysis (Worst-Case & 3-Sigma RSS)

| ID | Critical Fit / Clearance Loop | Nominal (mm) | WC Range (mm) | 3-Sigma RSS (mm) | Allowed (mm) | Status | Mitigation |
|---|---|---:|---:|---:|---|---|---|
| **TS-D04-01** | Booth Dog-Paced Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit) | 3.500 | `[3.050, 3.950]` | `[3.240, 3.760]` | `[1.50, 4.00]` | **`pass`** | WC max 3.95 mm stays strictly below the 4.0 mm canine toe/claw pinch ceiling across all 43 continuous-loop slats. |
| **TS-D04-02** | 6202-2RS Bearing OD in 6 mm 6061-T6 Belt Side Plate Unilateral ISO 286 H7 Bore | 0.018 | `[0.000, 0.036]` | `[0.004, 0.032]` | `[0.000, 0.050]` | **`pass`** | True unilateral H7 slip fit (0.000..+0.036 mm WC) in the belt side plates' drum bores, 792 mm apart, and the plinth plates' rear rotary drum bore. |
| **TS-D04-03** | Spring-Closed Rotary Odor Drum 6 mm Shore-50A EPDM Lip-Seal Compression | 2.200 | `[1.450, 2.950]` | `[1.659, 2.741]` | `[0.80, 3.60]` | **`pass`** | 2.20 mm nominal compression (36.7%; 1.45..2.95 mm WC) seals odor chamber reliably while letting torsion springs snap shut <= 0.50 s. |
| **TS-D04-04** | Rooftop Turret Ø224 mm Port to Ø204 mm 80 CFM Radial Impeller Tip Clearance | 10.000 | `[9.100, 10.900]` | `[9.466, 10.534]` | `[3.00, 14.00]` | **`pass`** | 10.00 mm nominal radial clearance (9.10..10.90 mm WC) prevents turret shroud rub under acoustic foam gasket compression. |
| **TS-D04-05** | Rear Sealed Waste Cassette & Graywater Drawer Vertical Bay Clearance | 4.000 | `[2.900, 5.100]` | `[3.344, 4.656]` | `[1.50, 7.50]` | **`pass`** | 4.00 mm nominal vertical clearance (2.90..5.10 mm WC) prevents binding while preserving 6 mm clearance below rotary drum. |
| **TS-D04-06** | Residential 760 mm Doorway Pass-Through Width Margin (Honest Tier B Tight Fit) | 10.000 | `[5.500, 14.500]` | `[7.307, 12.693]` | `[4.00, +inf]` | **`pass`** | 10.0 mm nominal (5.5 mm WC min) doorway clearance passes 30 in doors carefully; combined with 120 kg mass & 1.15 kg overhead louver keeps D04 honestly Tier B. |

## 3. Canine Dynamic Load, Slat Bending, Shaft/Bearing & Tip-Stability Screening

Governing canine envelope: **`48.0 kg`** max dog (`470.7 N` static, **`941.4 N`** `2g` trot impact, **`1176.8 N`** `2.5×` structural proof, **`72.0 kg`** `CTP-06` static tip load).

### 3a. Walking Slat & Relief-Grate Bending Support Screening (`hardware_status: unmeasured`)

| Option | Clear Span (mm) | Governing Load (N) | Bending Stress (MPa) | Yield (MPa) | Analytical SF | Midspan Sag (mm) | Verdict | Rationale |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `unsupported_580mm_birch_slat` | 580.0 | 470.7 | 73.87 | 55.0 | **`0.74x`** | 31.375 | **`REJECTED`** | 48 kg canine 2g trot load over unsupported 580 mm span drives bending stress to 74.1 MPa (> 55.0 MPa birch allowable, SF=0.74x). |
| `twin_pom_curved_glide_rails_193_3mm` | 193.3 | 282.4 | 14.77 | 55.0 | **`3.72x`** | 0.697 | **`RECOMMENDED`** | Twin under-slat POM-C rails (modeled in Rev C d04_frame) reduce birch bending stress to 14.8 MPa (SF=3.72x) and midspan sag to 0.70 mm. |
| `bare_grate_bars` | 502.0 | 282.4 | 1312.78 | 215.0 | **`0.16x`** | 95.229 | **`REJECTED`** | One paw would bend a bar for good. |
| `grate_bars_on_7_tray_ribs` | 64.8 | 282.4 | 169.33 | 215.0 | **`1.27x`** | 0.204 | **`RECOMMENDED`** | 7 ribs across the tray's window hold every bar up. The sum treats each length as cut at the ribs, which overstates the stress. |
| `tray_rib` | 292.0 | 282.4 | 140.26 | 215.0 | **`1.53x`** | 0.492 | **`RECOMMENDED`** | A rib carries the whole paw when it stands right on it. |

### 3b. Drum Shaft, ISO 281 Bearing Life & Tip Stability

- **Drum Shaft (`304 stainless steel (Ø15 mm passive drum shaft)`, `Ø15.0 mm`, `24.0 mm` overhang):** per-bearing radial load `340.4 N`, peak bending stress `24.65 MPa` (**`8.72x`** yield SF).
- **Drum Bearings (`6202-2RS sealed deep-groove (C = 7650 N)`, $C = 7650\text{ N}$):** on `Ø68 mm` drum at `449.4 RPM` with `1.5×` canine trot shock factor (`P = 510.5 N`), analytical ISO 281 life **$L_{10h} = 124,776\text{ hr}$** (`hardware_status: unmeasured`; washdown sealing/corrosion dominates service intervals).
- **Lateral Tip Stability (`CTP-06`):** `640 mm` foot stance gives `526.6 N·m` restoring moment and **`642.2 N`** freestanding tip threshold at `820 mm` shoulder height (**`4.55x`** vs `141.2 N` lateral dog lean; anchoring: `heavy_gravity_base_with_lockable_transport_casters`).

## 4. Drive, Safety Cutoff / Thermal & Odor Containment Screening

- **24 V 12 A SELV Power Budget, Hardware STO & Fail-Open Rooftop Damper (`LOUV1`):** 6 W standby + 42 W 80 CFM high-static HEPA/carbon blower + 171 W WASH_V (155 W rinse/breeze heater + 16 W NC solenoids) = 219.0 W peak (76.0% of 24 V 12 A IEC Class II SELV PSU); 38 W GATE_M runs sequentially. Dual-channel `OCC1` drops `KSAFE1`, and `PORT1` drops `KEST1` ahead of it, each in `<= 25 ms`; series `TFUSE1` trips at **`40 °C`**; torsion-spring `LOUV1` opens `10° -> 85°` in **`0.32 s`** (`<= 0.40 s`), keeping `D04` honestly **Tier B** (`119.8 kg`, `1.15 kg` overhead moving mass).
- **Passive Natural-Convection Stack Ventilation on Fan / Mains Loss:** Open front portal (`0.593 m²`) + open rooftop `LOUV1` (`0.0394 m²`, `0.94 m` stack) sustain `0.0393 m³/s` buoyancy airflow, holding steady interior CO₂ rise to **`164.5 ppm`** (`< 250 ppm`) and temperature rise to **`2.11 °C`** (`< 2.5 °C`).
- **Acoustic Shell Attenuation Screening (`46 dBA` Target):**

| Acoustic Enclosure Option | Source (dBA) | Attenuation (dB) | External Est. (dBA) | Verdict | Rationale |
|---|---:|---:|---:|---|---|
| `unlined_bare_aluminum_booth` | 62.0 | 2.0 | 60.0 | **`REJECTED`** | Unlined 5052 sheet-metal arch resonates around slat/blower frequencies, radiating ~60 dBA externally (> 58 dBA home cap). |
| `washable_closed_cell_foam_6mm_pc_baffled_inlet` | 62.0 | 16.0 | 46.0 | **`RECOMMENDED`** | 8 washable closed-cell acoustic foam tiles + 6 mm polycarbonate viewing panes + baffled rooftop turret cut external noise to ~46 dBA (unmeasured estimate). |

- **Power Supply & Fail-Open Damper Screening:**
  - **`powered_close_motorized_damper_without_spring_open` (`REJECTED`):** Motorized damper without mechanical spring return could trap stale air inside semi-enclosed booth on AC power failure.
  - **`iec_class_ii_24v_12a_selv_plus_fail_open_louv1` (`RECOMMENDED`):** 24 V 12 A (288 W) IEC Class II SELV PSU with dual-channel OCC1->KSAFE1 STO (<= 25 ms), KEST1 E-stop relay with manual reset, series 40 C TFUSE1, spring fail-open rooftop LOUV1 (<= 0.40 s), and permanently open walk-in portal.
- **Rooftop Dual-Stage HEPA H13 + `2.5 kg` Carbon Turret (`80 CFM`, `185 Pa` drop):**
  - `6` DXF relief slots (`0.0721 m²`) achieve **`0.524 m/s`** inward draw (`>= 0.25 m/s` target) and **`0.213 s` EBCT** (`>= 0.15 s` target; swap window `45-60 days (analytical VOC + dander capacity estimate, unmeasured)`).

| Blower / HEPA+Carbon Option | Static Pressure (Pa) | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |
|---|---:|---:|---:|---|---|
| `undersized_40cfm_axial_fan_on_hepa` | 65 | 0.145 | 0.425 | **`REJECTED`** | 40 CFM axial fan stalls against the 185 Pa HEPA H13 + 72 mm carbon stack, collapsing relief-grate velocity to 0.145 m/s (< 0.25 m/s). |
| `80cfm_high_static_radial_hepa_carbon` | 260 | 0.524 | 0.213 | **`RECOMMENDED`** | 80 CFM Ø204 mm backward-curved radial impeller delivers 260 Pa (> 185 Pa H13+carbon drop), drawing 0.524 m/s inward with 0.213 s EBCT through 2.5 kg carbon. |

## 5. Fastener Joint Schedule & Analytical Proof Margins (`hardware_status: unmeasured`)

| Joint ID | Location | Fastener Callout | Qty | Governing Load (N) | Per-Bolt Load (N) | Analytical Proof SF | Rec. Torque (N·m) | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| **FJ-D04-01** | 6 mm 6061-T6 base plinth side plates & 4x 100 kg lockable transport caster subframes | M6x25 A4-70 stainless flange bolts + rivnuts | 16 | 1176.8 | 73.5 | **`43.5x`** | 8.5 | `unmeasured` |
| **FJ-D04-02** | Rev C under-slat POM-C glide-rail transverse tie-bars & front riser pedestals | M6x20 A4-70 stainless SHCS + threadlocker | 8 | 941.4 | 117.7 | **`22.1x`** | 8.0 | `unmeasured` |
| **FJ-D04-03** | 6202-2RS slat-mill drum & rotary-gate bearing retainers on belt side plates and plinth plates | M6x25 A4-70 stainless SHCS + nyloc nuts | 8 | 941.4 | 117.7 | **`25.5x`** | 9.0 | `unmeasured` |
| **FJ-D04-04** | Semi-enclosed 5052-H32 acoustic arch shell, panoramic windows & 760 mm splash liners | M6x25 A4-70 flange bolts + closed-cell EPDM acoustic isolation washers | 24 | 540.0 | 22.5 | **`97.8x`** | 6.5 | `unmeasured` |
| **FJ-D04-05** | Rooftop dual-stage HEPA + 2.5 kg carbon turret housing & fail-open LOUV1 hinge clevis | M5x16 ISO 4762 A4-70 socket cap screws + nyloc nuts | 12 | 320.0 | 26.7 | **`75.0x`** | 4.8 | `unmeasured` |
| **FJ-D04-06** | Angles under the deck switches, two bolts each (sized for 2.5x the heaviest dog on one corner. The angle itself bends at 2108 N) | M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts | 16 | 9414.4 | 588.4 | **`5.9x`** | 4.5 | `unmeasured` |

## 6. Rev C CAD & DXF Redline Closures (Still `manufacturing_release: false` / `unmeasured`)

| Redline ID | Status | Rev C Closure Summary | Updated Artifact |
|---|---|---|---|
| **RL-D04-01** | `closed_in_rev_c_cad_and_dxf` | Twin curved under-slat POM-C glide rails (193.3 mm span) + widened 620 mm plinth trough + aligned Z=34..114 mm waste drawer modeled in d04_carbon_pod_booth.scad (lifting 48 kg 2g slat SF from 0.74x to 3.72x). | `cad/machines/d04_carbon_pod_booth.scad` |
| **RL-D04-02** | `closed_in_rev_c_cad_and_dxf` | 8 CNC/laser DXF plates compiled in d04_plates.scad matching 792 mm 6202-2RS bores, Ø224 mm rooftop turret port, 43 continuous slats, and 440x760 mm interior splash liners. | `cad/dxf/d04_plates.scad` |
| **RL-D04-03** | `closed_in_rev_c_cad_and_dxf` | 4 single-body Z=0 desktop-FDM prototype parts (Ø204 mm 80 CFM impeller, LOUV1 fail-open hinge bracket, filter latch, open-portal breakbeam hood) compiled in d04_printables.scad. | `cad/printables/d04_printables.scad` |

## 7. Linked Hardware Safety Chain (`D04`, Zero-Software Cutoff)

Vector schematic: [`docs/schematics/d04_safety_schematic.svg`](schematics/d04_safety_schematic.svg) · Bench qualification fixtures: [`docs/CTP_BENCH_TEST_RIG.md`](CTP_BENCH_TEST_RIG.md).

```mermaid
flowchart LR
    PSU1["PSU1: GFCI + IEC Class II PSU"]
    OCC1["OCC1: Dual-NC Deck Switches"]
    PORT1["PORT1: Open-Portal Guard & E-Stop"]
    KSAFE1["KSAFE1: Force-Guided STO Relay"]
    KEST1["KEST1: E-Stop Relay, Manual Start"]
    RST1["RST1: Press-and-Release Reset"]
    TFUSE1["TFUSE1: 40 C Thermal Cutoff"]
    GATE_M["GATE_M: Booth Rotary Seal Drive"]
    WASH_V["WASH_V: Wall & Grate Wash Manifold"]
    FAN1["FAN1: Carbon Plenum Blower"]
    LOUV1["LOUV1: Fail-Open Exhaust Louver"]
    MCU1["MCU1: Non-Safety Cycle MCU"]
    KCMD1["KCMD1: Command-Off Relay 1 (FG)"]
    KCMD2["KCMD2: Command-Off Relay 2 (FG)"]
    TEMP1["TEMP1: Heater Thermistor"]
    LED1["LED1: Fault Light"]
    PSU1 -->|"Isolated DC Bus"| KEST1
    OCC1 -->|"Dual-NC Occupied Cut"| KSAFE1
    PORT1 -->|"Series Hardware Trip"| KEST1
    KSAFE1 -->|"Switched Wash Rail"| TFUSE1
    PSU1 -->|"Dedicated Odor Rail"| FAN1
    FAN1 -->|"Fail-Open Vent Link"| LOUV1
    MCU1 -->|"Non-Safety Enable"| GATE_M
    MCU1 -->|"Non-Safety Enable"| WASH_V
    MCU1 -->|"Command Sense 1"| KCMD1
    MCU1 -->|"Command Sense 2"| KCMD2
    KCMD1 -->|"KCMD1 Blocks Start"| KSAFE1
    KCMD2 -->|"KCMD2 Blocks Start"| KSAFE1
    RST1 -->|"Manual Reset"| KEST1
    KEST1 -->|"Feed After E-Stop"| KSAFE1
    TEMP1 -->|"Heater Temperature"| MCU1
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
