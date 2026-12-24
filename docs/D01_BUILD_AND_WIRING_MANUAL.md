# D01 Step-by-Step Build & Wiring Harness Manual (`rev_c` / Rev C)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/d01/build-manual.json`](../machines/d01/build-manual.json) pending owner review.

> **Safety Warning:** QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All walking-deck and rear-dock circuits operate strictly at <= 24 V DC SELV.

- **Power Architecture:** `120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 10 A (240 W) SELV + Dual-Channel OCC1/PAW1 Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1 + Passive SPR_BRK`
- **Electrical Wires:** **`22`** · **Mechanical Linkages:** **`4`** · **Assembly Stages:** **`7`**
- **Printable Qualification Runbook:** [`D01_SHOP_CHECKLIST.md`](D01_SHOP_CHECKLIST.md)

![D01 Harness & Linkage Diagram](manuals/d01_harness_diagram.svg)

## 1. DIN Rail Terminal Block Map (`TB1`–`TB4`)

| Block | Domain | Voltage Rating | Color Code | Terminals |
|---|---|---|---|---|
| **TB1** | `DOM-SUPPLY` | 120 V AC GFCI-protected upstream only -> F1 5 A DIN fuse holder -> IEC Class II 240 W PSU | Gray / Barriered AC Cover | `TB1:1` (AC-L (via F1 5 A DIN fuse holder)), `TB1:2` (AC-N (return to GFCI cord)) |
| **TB2** | `DOM-SUPPLY` | 24 V DC SELV (UL 62368-1 ES1, 10 A / 240 W max) + isolated < 100 VA UL Class 2 / LPS 5 V buck | Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS) | `TB2:1` (+24 V Main Power Bus (via F2 12 A DIN fuse)), `TB2:2` (0 V SELV Star-Point Bus (16 AWG trunk from TB4:0V bar)), `TB2:3` (+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)), `TB2:4` (0 V KSAFE1 Relay Coil Return A2), `TB2:5` (+24 V Continuous 45 CFM Rear Carbon Blower (via F3 3 A DIN fuse)), `TB2:6` (0 V Continuous Blower Return), `TB2:7` (+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)), `TB2:8` (0 V Isolated 5 V LPS Buck Return), `TB2:9` (Isolated Optocoupled MCU1 -> GATE_M EN_PWM Signal Pair (non-safety)) |
| **TB3** | `DOM-STO` | 24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1) | Crimson / Safety Red | `TB3:1` (STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)), `TB3:2` (STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> PAW1:CH1_NC_IN)), `TB3:3` (STO Ch1 Monitor Return (PAW1:CH1_NC_OUT -> KSAFE1:S12)), `TB3:4` (STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)), `TB3:5` (STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> PAW1:CH2_NC_IN)), `TB3:6` (STO Ch2 Monitor Return (PAW1:CH2_NC_OUT -> KSAFE1:S22)) |
| **TB4** | `DOM-ACT` | 24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1 or PAW1 opens) | Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged) | `TB4:1` (Switched Rotary Drum Motor +24 V (via F6 5 A DIN fuse)), `TB4:2` (Rotary Drum Motor 0 V Return (bridged to TB4 0 V comb bar)), `TB4:3` (Switched Rinse Feed Upstream of TFUSE1 ONLY (via F7 10 A DIN fuse)), `TB4:4` (Thermal-Gated Rinse Supply Strictly Downstream of TFUSE1:OUT), `TB4:5` (Under-Dock Rinse Heater/Valve 0 V Return (bridged to TB4 0 V comb bar)) |

## 2. Point-to-Point Wiring Harness Schedule (`W-D01-01`–`W-D01-22`)

Every wire enforces **`ampacity >= 1.25×` circuit max current** AND **`ampacity >=` upstream branch fuse**, zero `MCU1` contact with `KSAFE1`/`TB3`, and `WASH_V` strictly downstream of `TFUSE1`.

| Wire ID | Net ID | From | Via | To | AWG (Ampacity) | Max I / Fuse | Color & Termination | Routing Note |
|---|---|---|---|---|---|---:|---|---|
| `W-D01-01` | `NET-D01-PWR` | `AC_GFCI:L` | `TB1:1` | `PSU1:AC_L` | `16 AWG` (`16.0 A`) | `2.20 A` / `F1 5.0 A` | Black (AC Hot) · Insulated bootlace ferrule | Barriered AC channel in rear IP54 bay; qualified review required |
| `W-D01-02` | `NET-D01-PWR` | `PSU1:AC_N` | `TB1:2` | `AC_GFCI:N` | `16 AWG` (`16.0 A`) | `2.20 A` / `F1 5.0 A` | White (AC Neutral) · Insulated bootlace ferrule | Paired in strain-relieved rear bulkhead grommet |
| `W-D01-03` | `NET-D01-PWR` | `PSU1:+24V` | `TB2:1` | `KSAFE1:13/23` | `16 AWG` (`16.0 A`) | `8.00 A` / `F2 12.0 A` | Amber (+24 V SELV) · Bootlace ferrule | 240 W SELV main feed via F2 12 A DIN fuse into KSAFE1 NO common inputs |
| `W-D01-04` | `NET-D01-PWR` | `TB4:0V_BAR` | `TB2:2` | `PSU1:0V` | `16 AWG` (`16.0 A`) | `8.00 A` / `F2 12.0 A` | Dark Blue (0 V SELV) · Bootlace ferrule | Star-point 0 V trunk from TB4 bridged comb bar back to PSU1 0 V |
| `W-D01-05` | `NET-D01-PWR` | `PSU1:+24V` | `TB2:3` | `KSAFE1:A1` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Amber/White (+24 V Coil) · Bootlace ferrule | Dedicated KSAFE1 A1 relay coil power via F5 1 A DIN fuse (separate from S11/S21) |
| `W-D01-06` | `NET-D01-PWR` | `KSAFE1:A2` | `TB2:4` | `PSU1:0V` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Blue/White (0 V Coil) · Bootlace ferrule | Dedicated KSAFE1 A2 relay coil return |
| `W-D01-07` | `NET-D01-FAN` | `PSU1:+24V` | `TB2:5` | `FAN1:+24V` | `18 AWG` (`12.0 A`) | `1.00 A` / `F3 3.0 A` | Green (+24 V Odor Rail) · Bootlace ferrule + IP65 plug | Unswitched continuous 45 CFM rear carbon plenum blower feed (22 W) |
| `W-D01-08` | `NET-D01-FAN` | `FAN1:0V` | `TB2:6` | `PSU1:0V` | `18 AWG` (`12.0 A`) | `1.00 A` / `F3 3.0 A` | Green/Black (0 V Odor) · Bootlace ferrule + IP65 plug | Continuous 45 CFM blower return |
| `W-D01-09` | `NET-D01-OCC` | `KSAFE1:S11` | `TB3:1` | `OCC1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red (STO Ch1) · Bootlace ferrule + IP67 M8 | Dual-channel STO Ch1 pulse out to 4x NC deck occupancy pad switches |
| `W-D01-10` | `NET-D01-OCC` | `OCC1:CH1_NC_OUT` | `TB3:2` | `PAW1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Orange (STO Ch1 Mid) · Bootlace ferrule | Series Ch1 link from OCC1 into covered roller-apron reed & E-stop NC contact |
| `W-D01-11` | `NET-D01-INT2` | `PAW1:CH1_NC_OUT` | `TB3:3` | `KSAFE1:S12` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/White (STO Ch1 Ret) · Bootlace ferrule | STO Ch1 monitor return strictly to KSAFE1:S12 (zero MCU1 tap) |
| `W-D01-12` | `NET-D01-OCC` | `KSAFE1:S21` | `TB3:4` | `OCC1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Black (STO Ch2) · Bootlace ferrule + IP67 M8 | Independent STO Ch2 pulse out to redundant OCC1 Ch2 NC switch bank |
| `W-D01-13` | `NET-D01-OCC` | `OCC1:CH2_NC_OUT` | `TB3:5` | `PAW1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Yellow (STO Ch2 Mid) · Bootlace ferrule | Series Ch2 link from OCC1 Ch2 into redundant PAW1 Ch2 NC contact |
| `W-D01-14` | `NET-D01-INT2` | `PAW1:CH2_NC_OUT` | `TB3:6` | `KSAFE1:S22` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Blue (STO Ch2 Ret) · Bootlace ferrule | STO Ch2 cross-fault monitored return to KSAFE1:S22 |
| `W-D01-15` | `NET-D01-ACT1` | `KSAFE1:14` | `TB4:1` | `GATE_M:+24V` | `18 AWG` (`12.0 A`) | `1.80 A` / `F6 5.0 A` | Sky Blue (Switched Gate) · Bootlace ferrule + IP65 plug | STO-gated 24 V rotary odor-drum planetary gearmotor feed (38 W peak) |
| `W-D01-16` | `NET-D01-ACT1` | `GATE_M:0V` | `TB4:2` | `TB4:0V_BAR` | `18 AWG` (`12.0 A`) | `1.80 A` / `F6 5.0 A` | Dark Blue (0 V Gate) · Bootlace ferrule | Rotary drum gearmotor 0 V return to TB4 bridged 0 V comb bar |
| `W-D01-17` | `NET-D01-THERM` | `KSAFE1:24` | `TB4:3` | `TFUSE1:IN` | `16 AWG` (`16.0 A`) | `6.60 A` / `F7 10.0 A` | Red/Sky (Switched Rinse Pre-TFUSE) · High-temp PTFE crimp ferrule | Upstream of 40 C mechanical bimetallic TFUSE1 ONLY (disjoint from TB4:4) |
| `W-D01-18` | `NET-D01-ACT2` | `TFUSE1:OUT` | `TB4:4` | `WASH_V:+24V` | `16 AWG` (`16.0 A`) | `6.60 A` / `F7 10.0 A` | Orange (Thermal-Protected Rinse) · High-temp PTFE crimp + IP67 plug | Strictly downstream of TFUSE1:OUT on isolated TB4:4 feeding 155 W rinse valve/heater |
| `W-D01-19` | `NET-D01-ACT2` | `WASH_V:0V` | `TB4:5` | `TB4:0V_BAR` | `16 AWG` (`16.0 A`) | `6.60 A` / `F7 10.0 A` | Dark Blue (0 V Rinse) · High-temp PTFE crimp ferrule | Under-dock rinse 0 V return to TB4 bridged 0 V comb bar |
| `W-D01-20` | `NET-D01-CMD` | `PSU1:+24V` | `TB2:7` | `MCU1:5V_BUCK_IN` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray (+24V->5V LPS Buck) · Bootlace ferrule | Isolated < 100 VA UL Class 2 / LPS buck feed powering non-safety MCU1 |
| `W-D01-21` | `NET-D01-CMD` | `MCU1:5V_BUCK_0V` | `TB2:8` | `PSU1:0V` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray/Black (0 V LPS Buck) · Bootlace ferrule | Isolated 5 V LPS buck return |
| `W-D01-22` | `NET-D01-CMD` | `MCU1:OPTO_TX` | `TB2:9` | `GATE_M:EN_PWM` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/White (Opto Non-Safety) · Shielded twisted pair + ferrule | Optocoupled non-safety phase enable to GATE_M; zero KSAFE1/TB3 access |

## 3. Mechanical Linkage & Preload Schedule

| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |
|---|---|---|---|---|---|---|
| `LK-D01-01` | `NET-D01-PASS` | `GATE_M -> SPR_BRK` | Dual stainless torsion return springs on rear rotary odor drum snapping flush against 6 mm Shore-50A EPDM gasket when GATE_M de-energizes | 2.20 mm nominal EPDM compression (1.45..2.95 mm WC); <= 0.50 s fail-closed return on AC mains loss | `TS-D01-03` / `FJ-D01-04` | Pull AC plug with drum held open at 90 deg; verify drum snaps sealed <= 0.50 s and grips paper feeler uniformly (CTP-03). |
| `LK-D01-02` | `NET-D01-PASS` | `GATE_M -> SPR_BRK` | Passive magnetic eddy drag caliper on front Ø68 mm aluminum slat-mill drum roller bringing unloaded coasting slats smoothly to rest | 0.000..+0.036 mm H7 6202-2RS bearing slip fit; 1.6 m/s unloaded deck coasts to 0.0 m/s <= 0.50 s with zero drive motor | `TS-D01-02` / `FJ-D01-03` | Spin dog-paced deck by hand to 1.6 m/s and verify smooth, quiet coast stop <= 0.50 s without jerky brake lockup. |
| `LK-D01-03` | `NET-D01-PASS` | `SPR_BRK -> SPR_BRK` | Rev C twin curved under-slat POM-C glide rails (Y=+/-93.35 mm, 186.7 mm clear span) + modular slat-end shroud clips (d01_slat_end_shroud_clip) | <= 3.50 mm nominal / <= 3.95 mm WC inter-slat gap; reduces 45 kg 2g slat bending SF from 0.82x to 4.11x | `TS-D01-01` / `FJ-D01-02` | Verify 4.0 mm paw-pinch no-go blade is rejected across all 42 continuous-loop slats and rails clear belt return slats by > 30 mm (CTP-02). |
| `LK-D01-04` | `NET-D01-PASS` | `SPR_BRK -> SPR_BRK` | Twin 15 N calibrated magnetic breakaway side-rail tether clips (d01_tether_breakaway_clip_15n) + rear wall anti-tip tether bracket | 50.0 mm nominal residential doorway pass-through margin (W=700 mm <= 760 mm); 3.24x freestanding lateral tip SF | `TS-D01-06` / `FJ-D01-05` | Pull-test magnetic tether clip release near ~15 N assumption and confirm rear wall anti-tip bracket torque at 6.0 N*m. |

## 4. Pre-Power Multimeter Safety Gates

| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |
|---|---|---|---|---|
| **PPG-D01-01** | AC Mains Isolation & IP54 Barrier Verification (Unplugged) | True-RMS multimeter (continuity & Megaohm range) | With GFCI cord unplugged, verify clear polycarbonate barrier over TB1 and measure > 10 MOhm between TB1 AC pins and TB2/TB3/TB4 24 V SELV rails. | Open circuit (> 10 MOhm) between 120 V AC mains and all 24 V SELV chassis/deck circuits. |
| **PPG-D01-02** | MCU1 Complete Hardware Isolation from KSAFE1 & TB3 | Multimeter continuity across MCU1 pins to TB3:1..6 and KSAFE1 coil/contacts | Verify MCU1 connects ONLY to TB2:7..8 (5 V LPS buck) and TB2:9 (optocoupled GATE_M enable) with zero continuity to TB3 or KSAFE1. | Zero electrical path from non-safety MCU1 to KSAFE1 coil or dual-channel STO inputs. |
| **PPG-D01-03** | Dual-Channel OCC1 + PAW1 Series STO Open-on-Trip Check | Multimeter continuity across TB3:1-3 (Ch1: S11-S12) and TB3:4-6 (Ch2: S21-S22) | Confirm < 1.0 Ohm closed unloaded; then place 5.0 kg ballast on deck (OCC1) and trigger apron/E-stop (PAW1) individually. | BOTH Ch1 and Ch2 open cleanly (> 1 MOhm) under EITHER 5.0 kg ballast OR PAW1/E-stop trip. |
| **PPG-D01-04** | Isolated TB4:3/4 40 C Mechanical TFUSE1 Series Proof | Multimeter continuity across TB4:3 (W-D01-17) vs TB4:4 (W-D01-18 -> WASH_V:+24V) | Lift TFUSE1:OUT spade terminal and verify infinite resistance (OL) between TB4:3 and TB4:4/WASH_V:+24V (zero bridge jumper). | Disconnecting TFUSE1 completely isolates WASH_V heater/valve supply. |
| **PPG-D01-05** | Branch Fuse Rating & Polarity Pre-Energization Audit | Visual inspection + multimeter ohm check across TB2/TB4 | Verify F1=5A, F2=12A, F3=3A, F4=0.5A, F5=1A, F6=5A, F7=10A seated and > 100 Ohm between +24 V and 0 V rails. | All 7 branch fuses match schedule and zero short-circuit on +24 V SELV or DOM-ACT buses. |

## 5. Step-by-Step Assembly Sequence (7 Stages)

### Stage 1 (`STG-D01-01`): 3030 Base Frame, Side Chassis Rail Plates & Rev C Under-Slat Glide Rails

- **DXF Plates:** `d01_chassis_side_rail_plate.dxf`
- **Desktop-FDM STLs:** `d01_slat_end_shroud_clip.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D01-01** (`16x` M6x16 A4-70 stainless SHCS + 3030 T-nuts + serrated washers @ **`8.0 N·m`**); **FJ-D01-02** (`8x` M6x20 A4-70 stainless SHCS + threadlocker @ **`8.0 N·m`**)
- **Tolerance Checks:** **TS-D01-06** (nom `50.000 mm`, WC `[43.000, 57.000] mm`)

1. Inspect both 6 mm 6061-T6 side chassis plates (d01_chassis_side_rail_plate.dxf) for 782.0 mm-spaced Ø35 mm H7 drum bores and rear drawer cutout.
2. Bolt side rails to 3030 base extrusions, front ramp, and stationary tether arch via FJ-D01-01 (16x M6x16 @ 8.0 N*m) verifying overall width <= 700 mm (50 mm doorway margin, TS-D01-06).
3. Fasten Rev C transverse tie-bars (X=-125, +545, Z=184 mm), front riser pedestals, twin curved POM-C glide rails (Y=+/-93.35 mm, 186.7 mm span), and 6x d01_slat_end_shroud_clip units via FJ-D01-02 @ 8.0 N*m.

### Stage 2 (`STG-D01-02`): 6202-2RS Drum Rollers, Passive Magnetic Drag Brake & 42 Walking Slats

- **DXF Plates:** `d01_tpe_birch_slat_core.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D01-03** (`8x` M6x25 A4-70 stainless SHCS + nyloc nuts @ **`9.0 N·m`**)
- **Tolerance Checks:** **TS-D01-02** (nom `0.018 mm`, WC `[0.000, 0.036] mm`); **TS-D01-01** (nom `3.500 mm`, WC `[3.050, 3.950] mm`)

1. Slip-fit 6202-2RS sealed bearings into the unilateral H7 Ø35 mm side-chassis bores (0.000..+0.036 mm WC fit, TS-D01-02) and secure retainers via FJ-D01-03 @ 9.0 N*m.
2. Mount front/rear Ø68 mm passive aluminum drum rollers with the passive magnetic drag brake caliper on the front roller (LK-D01-02; zero belt drive motor).
3. Assemble 42 marine-sealed birch core slats (d01_tpe_birch_slat_core.dxf + 2 mm vulcanized TPE tread) into the endless belt loop on 42.0 mm pitch and verify <= 3.50 mm nominal / <= 3.95 mm WC anti-claw gap (TS-D01-01; LK-D01-03).

### Stage 3 (`STG-D01-03`): Rear Sloped Sump Funnel, Spring-Closed Rotary Drum & Twist-Bagger Drawer

- **DXF Plates:** `d01_rear_sump_funnel_blank.dxf`, `d01_rear_potty_relief_grate.dxf`
- **Desktop-FDM STLs:** `d01_twist_bagger_funnel_collar.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D01-04** (`6x` M5x16 ISO 4762 A4-70 socket cap screws @ **`4.8 N·m`**)
- **Tolerance Checks:** **TS-D01-03** (nom `2.200 mm`, WC `[1.450, 2.950] mm`); **TS-D01-05** (nom `4.000 mm`, WC `[2.900, 5.100] mm`)

1. Seat the 2 mm 304 SS rear sump funnel (d01_rear_sump_funnel_blank.dxf) and bolt d01_twist_bagger_funnel_collar beneath the rotary drum drop chute.
2. Mount GATE_M 24 V planetary gearmotor and dual torsion return springs (SPR_BRK) via FJ-D01-04 @ 4.8 N*m, adjusting the 6 mm EPDM perimeter seal to 2.20 mm compression (TS-D01-03; LK-D01-01).
3. Install the 80 mm slide-out twist-bagger + urine bottle drawer in the 84 mm chassis bay (4.0 mm nominal clearance, TS-D01-05), under-dock rinse bar with thermally bonded 40 C TFUSE1, and 3 mm 304 SS relief grate (d01_rear_potty_relief_grate.dxf).

### Stage 4 (`STG-D01-04`): Rear 45 CFM Carbon Plenum Baffle, Ø168 mm Radial Impeller & 1.2 kg Carbon Bed

- **DXF Plates:** `d01_carbon_plenum_baffle.dxf`
- **Desktop-FDM STLs:** `d01_45cfm_radial_impeller_168mm.stl`
- **Tolerance Checks:** **TS-D01-04** (nom `6.000 mm`, WC `[5.100, 6.900] mm`)

1. Fasten d01_carbon_plenum_baffle.dxf (Ø180 mm central intake port) to the rear carbon plenum bulkhead with closed-cell EPDM perimeter gasket.
2. Mount the balanced PETG-CF d01_45cfm_radial_impeller_168mm onto the 24 V brushless blower shaft and spin by hand to verify 6.00 mm radial tip clearance (5.10..6.90 mm WC, TS-D01-04).
3. Insert the 1.2 kg replaceable pelletized carbon bed cartridge (300 x 240 x 42 mm, 0.142 s EBCT, 0.306 m/s inward capture velocity).

### Stage 5 (`STG-D01-05`): 600 mm Polycarbonate Splash Shields, 15 N Breakaway Clips & Wall Anti-Tip Tether

- **DXF Plates:** `d01_rear_splash_guard_panel.dxf`
- **Desktop-FDM STLs:** `d01_tether_breakaway_clip_15n.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D01-05** (`12x` M6x20 A4-70 button-head screws + EPDM sealing washers @ **`6.0 N·m`**)

1. Bolt both removable 600 mm polycarbonate side splash shields (d01_rear_splash_guard_panel.dxf) and rear splash panel with EPDM washers via FJ-D01-05 @ 6.0 N*m.
2. Mount twin d01_tether_breakaway_clip_15n assemblies onto the side guide rails and verify ~15 N breakaway pull release (LK-D01-04).
3. Anchor rear wall anti-tip tether bracket before any 67.5 kg CTP-06 deadweight proof testing.

### Stage 6 (`STG-D01-06`): IP54 DIN Rail Enclosure (TB1-TB4), 240 W SELV PSU & 22-Wire Harness

1. Mount rear IP54 electrical enclosure above the rear dock splash plane with TB1 (barriered AC), TB2 (24 V SELV/LPS), TB3 (red STO), TB4 (sky-blue DOM-ACT), IEC Class II 24 V 10 A PSU, and KSAFE1.
2. Terminate all 22 UL 1015/2464 wires (W-D01-01..W-D01-22) with ferrules and perform 20 N tug tests, keeping TB3 dual-channel OCC1->PAW1 STO isolated from MCU1 (TB2:7..9) and TFUSE1 isolated across TB4:3/4.
3. Verify zero jumper bridge between TB4:3 (pre-TFUSE1) and TB4:4 (post-TFUSE1 -> WASH_V).

### Stage 7 (`STG-D01-07`): Pre-Power Multimeter Gates (PPG-D01-01..05) & Unmanned CTP-01..CTP-06

1. With AC cord unplugged, pass all 5 Pre-Power Multimeter Safety Gates (PPG-D01-01 through PPG-D01-05).
2. Energize via GFCI outlet only after qualified owner review; confirm 24.0 V on TB2 and 0.0 V on TB4 whenever 5.0 kg ballast sits on deck OR PAW1/E-stop trips.
3. Execute unmanned CTP-01 through CTP-06 using docs/D01_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.build_manual --check
```
