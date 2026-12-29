# D05 Step-by-Step Build & Mechanical Rigging Manual (`rev_c` / Rev C)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/d05/build-manual.json`](../machines/d05/build-manual.json) pending owner review.

> **Safety Warning:** ZERO ELECTRICAL CIRCUITS (0 V, 0 W): No mains wiring, batteries, or motors exist on D05. Mechanical pinch, torsion-spring snapback, and 67.5 kg deadweight handling still require eye/hand protection and human review.

- **Power Architecture:** `0 W Zero-Electronics Pure Mechanical Architecture (Dog-Paced Curved Slat-Mill + C110 Copper Eddy Brake + Deck-Weight POM-C Stop-Collar Lockout)`
- **Electrical Wires:** **`0`** · **Mechanical Linkages:** **`8`** · **Assembly Stages:** **`7`**
- **Printable Qualification Runbook:** [`D05_SHOP_CHECKLIST.md`](D05_SHOP_CHECKLIST.md)

![D05 Harness & Linkage Diagram](manuals/d05_linkage_diagram.svg)

## 1. Zero-Electronics Confirmation (`0 W` / `0` Electrical Wires)

- **`electrical_wire_count: 0`**, **`terminal_blocks: []`**, **`wiring_harness: []`** — verified fail-closed by `dog_machines.build_manual --check`.
- All speed regulation, occupancy lockout, waste drum sealing, and odor trapping rely strictly on passive mechanical hardware.


## 2. Mechanical Linkage & Preload Schedule

| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |
|---|---|---|---|---|---|---|
| `LK-D05-01` | `NET-D05-K1` | `PAW_DRV -> EDDY1` | Dog-paced curved walking slats drive front Ø68 mm aluminum roller stepped hub (Ø15->Ø20 mm) bolted to Ø190 x 6 mm C110 copper flywheel | 0.000..+0.036 mm H7 6202-2RS bearing slip fit inside flanged steel sleeves; zero belt motor | `TS-D05-02` / `FJ-D05-03` | Spin deck by hand; slats coast smoothly (~42 dBA) and stop immediately when push ceases. |
| `LK-D05-02` | `NET-D05-K1` | `EDDY1 -> EDDY1` | Dual-Halbach neodymium magnet caliper (d05_eddy_caliper_magnet_carrier) straddling C110 copper disc with thumb-screw drag adjuster | 2.00 mm nominal per-side air gap (1.60..2.40 mm WC); zero mechanical rub | `TS-D05-03` / `FJ-D05-03` | Verify 1.6 mm feeler passes freely on both copper faces across full 360 deg rotation. |
| `LK-D05-03` | `NET-D05-M1` | `PAW_DRV -> WT_SPR` | 4x 25 N stainless compression springs under curved walking deck rail frame sensing canine occupancy mechanically | 100 N total spring stack preload; deflects deck yoke cleanly under >= 4.0 kg (5.0 kg CTP-01 ballast) | `TS-D05-04` / `FJ-D05-01` | Confirm full deck rebound to unloaded stop when 5.0 kg ballast is lifted. |
| `LK-D05-04` | `NET-D05-M2` | `WT_SPR -> CAM_LCK` | Deck deflection pushrod pivots POM-C mechanical latch cam (10 mm CNC plate or 14 mm FDM prototype w/ +4 mm clevis spacer) on flanged bronze bushing | Free pivot clearance 0.15 mm on M6 shoulder bolt; zero binding across 12 deg engagement arc | `TS-D05-04` / `FJ-D05-04` | Verify latch drops smoothly into engagement under 5.0 kg deck ballast and retracts cleanly unloaded. |
| `LK-D05-05` | `NET-D05-M3` | `CAM_LCK -> PEDAL1` | 16 mm-neck POM-C latch hook positively engages keyed Ø90 mm (r=45 mm) steel stop collar on continuous Ø18 mm rotary pedal shaft at Z=152 mm | 9.00 mm nominal radial cam overlap (7.60..10.40 mm WC); resists 150 N foot abuse (13.8x shear SF) | `TS-D05-04` / `FJ-D05-04` | Under 5.0 kg ballast, apply 150 N via pedal_abuse_load_adapter; drum rotation must stay <= 1.0 deg (CTP-01). |
| `LK-D05-06` | `NET-D05-W1` | `PEDAL1 -> DRUM1` | Outboard 8 mm 6061-T6 foot-pedal crank arm (d05_pedal_crank_arm.dxf) keyed to continuous Ø18 mm shaft rotating rear odor drum | Outboard treadle clears 18 mm inset birch cheek within <= 680 mm doorway width (68 mm margin) | `TS-D05-06` / `FJ-D05-04` | With deck unloaded, confirm smooth 90 deg manual pedal dump stroke with zero cheek scrape. |
| `LK-D05-07` | `NET-D05-W1` | `DRUM1 -> DRUM1` | Dual stainless torsion return springs closing rotary waste drum flush against 6 mm Shore-50A EPDM D-profile perimeter gasket | 2.20 mm nominal EPDM compression (36.7%; 1.45..2.95 mm WC); <= 0.5 s snapback on release | `TS-D05-05` / `FJ-D05-05` | Release pedal from full stroke; confirm <= 0.5 s return and uniform EPDM pinch on paper strip (CTP-03). |
| `LK-D05-08` | `NET-D05-W2` | `DRUM1 -> CHAR1` | Sealed waste drop chute into HDPE charcoal bin paired with 35 mm water-head gravity urine U-trap siphon and tool-free 0.9 kg charcoal chimney | 35.0 mm nominal water seal (343.2 Pa barrier, >= 30 mm CTP-05 min); 0 W / 0 CFM passive diffusion | `TS-D05-05` / `FJ-D05-05` | Prime urine siphon with 150 mL water, measure >= 30 mm seal head, and lift/reseat charcoal cassette tool-free. |

## 3. Pre-Test Mechanical Safety Gates

| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |
|---|---|---|---|---|
| **PPG-D05-01** | Zero-Electronics / 0 W Configuration Confirmation | Visual inspection across entire chassis | Confirm zero mains cords, zero batteries, zero electrical wires, zero motors, and zero heaters exist on unit. | 0 electrical wires and 0 W power draw confirmed. |
| **PPG-D05-02** | Ventilated Flywheel Shroud & Pinch-Guard Clearance Audit | 12 mm probe spine (paw_pinch_go_nogo_gauge) + visual check | Confirm ventilated mesh flywheel guard is bolted solid clear of front stanchion (X=712 vs 596) and probe cannot touch copper disc or rollers. | Zero exposed roller or flywheel nip points; open mesh preserves vented h=38 W/m^2K cooling. |
| **PPG-D05-03** | Keyed Ø90 mm Stop Collar & Latch Neck Inspection | Vernier caliper + feeler gauge | Verify stop-collar keyway set screws seated with threadlocker, latch neck >= 14.0 mm (16 mm Rev B), and radial overlap >= 7.6 mm under 5.0 kg ballast. | Positive mechanical lockout verified before applying 150 N pedal test load. |
| **PPG-D05-04** | Marine Varnish Seal & Drip-Tray Seam Check | Visual inspection + food-safe silicone bead check | Inspect all 18 mm Baltic birch edges around rear relief grate and drip tray for continuous marine polyurethane + silicone perimeter bead. | Zero unsealed exposed end-grain near washdown / urine drainage zone. |

## 4. Step-by-Step Assembly Sequence (7 Stages)

### Stage 1 (`STG-D05-01`): Sealed 18 mm Baltic Birch Cheeks, Crossbars & Rev C Transverse Rail Tie-Bars

- **DXF Plates:** `d05_birch_side_cheek.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D05-01** (`16x` M6x40 A4 stainless barrel bolts + brass M6 threaded wood inserts @ **`4.5 N·m`**)
- **Tolerance Checks:** **TS-D05-06** (nom `68.000 mm`, WC `[61.000, 75.000] mm`)

1. Inspect both CNC 18 mm marine-sealed Baltic birch side cheeks (d05_birch_side_cheek.dxf) for Ø42 mm flanged-sleeve bores at 772.0 mm spacing (Y=+49 / Z=169) and Ø28 mm rotary bore (Y=+32 / Z=152).
2. Install brass M6 threaded wood inserts and bolt cheeks to floor crossbars, timber guide arch, and Rev C transverse rail tie-bars (544 mm span at X=-125, +545, Z=174 mm with front Z=180..198 mm riser pedestals seating rising rails) via FJ-D05-01 at 4.5 N*m.
3. Verify total assembled chassis width <= 680 mm (68 mm doorway pass-through margin, TS-D05-06).

### Stage 2 (`STG-D05-02`): Flanged Steel H7 Bearing Sleeves (6202-2RS) & Curved Under-Slat POM-C Glide Rails

- **Desktop-FDM STLs:** `d05_curved_glide_rail_segment.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D05-02** (`12x` M5x25 A4 stainless bolts + oversized backing washers + nyloc nuts @ **`3.5 N·m`**)
- **Tolerance Checks:** **TS-D05-02** (nom `0.018 mm`, WC `[0.000, 0.036] mm`)

1. Bolt flanged steel H7 sleeves into the Ø42 mm birch counterbores using FJ-D05-02 M5x25 bolts + oversized backing washers + nylocs at 3.5 N*m.
2. Slip-fit 6202-2RS ABEC-5 low-noise bearings into the steel H7 bores (0.000..+0.036 mm fit, isolated from birch moisture swell, TS-D05-02).
3. Mount the 6x d05_curved_glide_rail_segment units along Y=+/-90 mm bolted to the Rev C Z=174 mm tie-bars (180 mm clear slat span, SF=3.77x).

### Stage 3 (`STG-D05-03`): Curved Elastomer Walking Slats & C110 Copper Eddy-Current Flywheel Hub

- **DXF Plates:** `d05_eddy_flywheel_disc.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D05-03** (`4x` M5x16 ISO 4762 A4-70 socket cap screws + medium threadlocker @ **`4.0 N·m`**)
- **Tolerance Checks:** **TS-D05-01** (nom `3.500 mm`, WC `[3.100, 3.900] mm`)

1. Seat front/rear Ø68 mm passive aluminum drum rollers (stepped Ø15->Ø20 mm front hub) and wrap the 42 curved TPE-over-birch walking slats, which close the loop with 6.4 mm of slack.
2. Check inter-slat spacing along the entire curved deck with the stepped gauge (<= 3.5 mm nominal, <= 3.90 mm WC, TS-D05-01).
3. Bolt the Ø190 x 6 mm vented C110 copper flywheel (d05_eddy_flywheel_disc.dxf) to the front roller hub flange using FJ-D05-03 M5x16 socket caps + medium threadlocker at 4.0 N*m (LK-D05-01).

### Stage 4 (`STG-D05-04`): Dual-Halbach Magnet Caliper 2.0 mm Air-Gap Calibration & Ventilated Shroud

- **Desktop-FDM STLs:** `d05_eddy_caliper_magnet_carrier.stl`
- **Tolerance Checks:** **TS-D05-03** (nom `2.000 mm`, WC `[1.600, 2.400] mm`)

1. Seat opposing neodymium magnet blocks into d05_eddy_caliper_magnet_carrier (verify attracting N-S polarity across the 10.0 mm yoke gap before clamping).
2. Shim caliper symmetrically across the 6 mm copper disc to set 2.00 mm nominal per-side air gap (1.60..2.40 mm WC, TS-D05-03; LK-D05-02) and confirm zero scrape over 10 full turns.
3. Install the ventilated slotted flywheel shroud clear of the front stanchion; never block ventilation slots (required to hold <= 45 C during 20 min CTP-06 spin).

### Stage 5 (`STG-D05-05`): 25 N Deck-Weight Springs, Keyed Ø90 mm Stop Collar & POM-C Latch Cam Rigging

- **DXF Plates:** `d05_weight_interlock_latch.dxf`, `d05_pedal_crank_arm.dxf`
- **Desktop-FDM STLs:** `d05_weight_interlock_latch_14mm.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D05-04** (`4x` M6 hardened stainless shoulder bolt + flanged bronze sleeve bushing @ **`4.2 N·m`**)
- **Tolerance Checks:** **TS-D05-04** (nom `9.000 mm`, WC `[7.600, 10.400] mm`)

1. Install the 4x 25 N compression deck-weight springs (LK-D05-03) and route the continuous Ø18 mm rotary shaft through both birch cheeks at Z=152 mm with the keyed Ø90 mm steel stop collar aligned to the latch plane.
2. Mount the POM-C interlock latch cam (10 mm CNC d05_weight_interlock_latch.dxf or 14 mm FDM d05_weight_interlock_latch_14mm with +4.0 mm clevis spacer stack) and outboard 6061 crank arm (d05_pedal_crank_arm.dxf) via FJ-D05-04 M6 shoulder bolts + bronze bushings at 4.2 N*m.
3. Place 5.0 kg dummy ballast on deck and verify >= 7.60 mm (9.00 mm nominal, TS-D05-04) positive hook engagement on the Ø90 mm stop collar (LK-D05-04/05).

### Stage 6 (`STG-D05-06`): Spring-Closed EPDM Rotary Odor Drum, Gravity Siphon & Passive Charcoal Chimney

- **Desktop-FDM STLs:** `d05_charcoal_chimney_cartridge.stl`
- **Tolerance Checks:** **TS-D05-05** (nom `2.200 mm`, WC `[1.450, 2.950] mm`)

1. Bond 6 mm Shore-50A EPDM D-profile seal around the rotary odor drum seat, wind dual stainless torsion return springs, and verify 2.20 mm (36.7%) compression and <= 0.5 s fail-closed return (TS-D05-05; LK-D05-06/07).
2. Install slide-out charcoal drop bin, prime the gravity urine U-trap siphon (>= 35 mm water head), and drop in the filled 0.9 kg d05_charcoal_chimney_cartridge (LK-D05-08).
3. Mount the manual T-handle squeegee wash cassette on rear drip-tray rails.

### Stage 7 (`STG-D05-07`): Rear Relief Grate, 590 mm Splash Shields & Unmanned CTP-01..CTP-06 Qualification

- **DXF Plates:** `d05_grate_support_frame.dxf`, `d05_splash_guard_panel.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D05-05** (`12x` M6x25 A4 button-head screws + EPDM sealing washers + birch inserts @ **`2.8 N·m`**)

1. Seat the 3 mm 304 SS slotted rear relief grate (d05_grate_support_frame.dxf) on alignment dowels and fasten both 590 mm polycarbonate splash guards (d05_splash_guard_panel.dxf) with EPDM washers via FJ-D05-05 at 2.8 N*m.
2. Pass all 4 Pre-Test Mechanical Safety Gates (PPG-D05-01 through PPG-D05-04).
3. Execute unmanned CTP-01 through CTP-06 using docs/D05_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.build_manual --check
```
