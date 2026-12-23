# D02 Step-by-Step Build & Wiring Harness Manual (`rev_b` / Rev C)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/d02/build-manual.json`](../machines/d02/build-manual.json) pending owner review.

> **Safety Warning:** QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All deck/sump circuits operate strictly at <= 24 V DC SELV.

- **Power Architecture:** `120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 12 A (288 W) SELV + Dual-Channel Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1`
- **Electrical Wires:** **`18`** · **Mechanical Linkages:** **`1`** · **Assembly Stages:** **`8`**
- **Printable Qualification Runbook:** [`D02_SHOP_CHECKLIST.md`](D02_SHOP_CHECKLIST.md)

![D02 Harness & Linkage Diagram](manuals/d02_harness_diagram.svg)

## 1. DIN Rail Terminal Block Map (`TB1`–`TB4`)

| Block | Domain | Voltage Rating | Color Code | Terminals |
|---|---|---|---|---|
| **TB1** | `DOM-SUPPLY` | 120 V AC GFCI-protected upstream only -> F1 5 A fuse -> IEC Class II PSU | Gray / Barriered AC Cover | `TB1:1` (AC-L (via F1 5 A slow-blow)), `TB1:2` (AC-N (return to GFCI cord)) |
| **TB2** | `DOM-SUPPLY` | 24 V DC SELV (UL 62368-1 ES1, 12 A max) + < 100 VA UL Class 2 / LPS 5 V logic tap | Amber (+24 V) / Blue (0 V) | `TB2:1` (+24 V Main Bus (via F2 15 A)), `TB2:2` (0 V SELV Common), `TB2:3` (+24 V Continuous Odor Fan (via F3 3 A)), `TB2:4` (0 V Odor Fan Return), `TB2:5` (+24 V Hardware-STO Chain Supply (via F5 1 A)), `TB2:6` (Isolated 5 V LPS Command Bus (via F4 0.5 A)) |
| **TB3** | `DOM-STO` | 24 V DC 1 A fused dual-channel NC safety loop (strictly isolated from MCU1) | Crimson / Safety Red | `TB3:1` (STO +24 V Feed -> OCC1 Ch1/Ch2 NC In), `TB3:2` (OCC1 Ch1 NC Return -> KSAFE1 S11/S12), `TB3:3` (OCC1 Ch2 NC Return -> KSAFE1 S21), `TB3:4` (PAW1 Apron/E-Stop NC Series -> KSAFE1 S22/A1) |
| **TB4** | `DOM-ACT` | 24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1/PAW1 open) | Sky Blue (+24 V Switched) / Dark Blue (0 V) | `TB4:1` (Switched Belt +24 V (via F6 10 A)), `TB4:2` (Belt 0 V Return), `TB4:3` (Switched Scraper +24 V (via F7 5 A)), `TB4:4` (Scraper 0 V Return), `TB4:5` (Switched Wash Feed -> TFUSE1 40 C Cutoff (via F8 10 A)), `TB4:6` (Wash Heater/Solenoid 0 V Return) |

## 2. Point-to-Point Wiring Harness Schedule (`W-D02-01`–`W-D02-18`)

Every wire enforces **`ampacity >= 1.25×` circuit max current** AND **`ampacity >=` upstream branch fuse**, zero `MCU1` contact with `KSAFE1`/`TB3`, and `WASH_V` strictly downstream of `TFUSE1`.

| Wire ID | Net ID | From | Via | To | AWG (Ampacity) | Max I / Fuse | Color & Termination | Routing Note |
|---|---|---|---|---|---|---:|---|---|
| `W-D02-01` | `NET-D02-PWR` | `AC_GFCI:L` | `TB1:1` | `PSU1:AC-L` | `16 AWG` (`16.0 A`) | `2.50 A` / `F1 5.0 A` | Black (UL 1015 600V) · 1.5 mm^2 insulated bootlace ferrule | Keep strictly inside IP54 barriered mains compartment; >= 8 mm creepage from SELV. |
| `W-D02-02` | `NET-D02-PWR` | `AC_GFCI:N` | `TB1:2` | `PSU1:AC-N` | `16 AWG` (`16.0 A`) | `2.50 A` / `F1 5.0 A` | White (UL 1015 600V) · 1.5 mm^2 insulated bootlace ferrule | Route paired with W-D02-01 inside strain-relieved mains gland. |
| `W-D02-03` | `NET-D02-PWR` | `PSU1:+24V` | `TB2:1` | `KSAFE1:13/23/33` | `14 AWG` (`20.0 A`) | `12.00 A` / `F2 15.0 A` | Brown/Red (SELV +24V) · 2.5 mm^2 insulated bootlace ferrule + bridge bar | Main SELV feeder sized >= 1.25x 12 A PSU rating (20 A ampacity) and >= 15 A F2 fuse. |
| `W-D02-04` | `NET-D02-PWR` | `PSU1:0V` | `TB2:2` | `KSAFE1:A2` | `14 AWG` (`20.0 A`) | `12.00 A` / `F2 15.0 A` | Blue (SELV 0V) · 2.5 mm^2 insulated bootlace ferrule | Star-point 0 V common return tying PSU1 to TB2 distribution rail and KSAFE1 A2. |
| `W-D02-05` | `NET-D02-FAN` | `PSU1:+24V_BUS` | `TB2:3` | `FAN1:+24V` | `18 AWG` (`12.0 A`) | `1.20 A` / `F3 3.0 A` | Orange (Continuous Odor) · 1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2 | Unswitched continuous 28 W odor rail; remains active when KSAFE1 opens on occupancy. |
| `W-D02-06` | `NET-D02-FAN` | `FAN1:0V` | `TB2:4` | `PSU1:0V_BUS` | `18 AWG` (`12.0 A`) | `1.20 A` / `F3 3.0 A` | Blue/White · 1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2 | Route along rear dry cable duct clear of washdown spray zone. |
| `W-D02-07` | `NET-D02-OCC` | `PSU1:+24V_STO` | `TB3:1` | `OCC1:CH1_CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Red/Yellow (STO Feed) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Feeds all 4 corner load-cell NC safety relays inside d02_load_cell_isolation_mount. |
| `W-D02-08` | `NET-D02-OCC` | `OCC1:CH1_NC_OUT` | `TB3:2` | `KSAFE1:S11/S12` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Red/Yellow (STO Ch1) · 0.5 mm^2 insulated ferrule | Redundant STO channel 1; opens passively whenever >= 5 kg dog stands on deck. |
| `W-D02-09` | `NET-D02-OCC` | `OCC1:CH2_NC_OUT` | `TB3:3` | `KSAFE1:S21` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Red/Violet (STO Ch2) · 0.5 mm^2 insulated ferrule | Cross-fault monitored second NC channel; physically separated from Ch1 sleeve. |
| `W-D02-10` | `NET-D02-INT2` | `PAW1:ESTOP_APRON_NC` | `TB3:4` | `KSAFE1:S22/A1` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Red/Black (E-Stop/Apron) · 0.5 mm^2 insulated ferrule | Series front/rear roller apron NC + latching E-stop mushroom dropping KSAFE1 coil. |
| `W-D02-11` | `NET-D02-ACT1` | `KSAFE1:14` | `TB4:1` | `BELT_M:+24V` | `16 AWG` (`16.0 A`) | `6.00 A` / `F6 10.0 A` | Sky Blue (Switched Belt) · 1.5 mm^2 insulated ferrule + IP67 XT60/Deutsch | STO-gated belt motor & spring-brake release supply; reads 0 V when KSAFE1 drops. |
| `W-D02-12` | `NET-D02-ACT1` | `BELT_M:0V` | `TB4:2` | `PSU1:0V_BUS` | `16 AWG` (`16.0 A`) | `6.00 A` / `F6 10.0 A` | Dark Blue (Actuator 0V) · 1.5 mm^2 insulated ferrule | Twisted with W-D02-11 to minimize brushless EMI. |
| `W-D02-13` | `NET-D02-ACT2` | `KSAFE1:24` | `TB4:3` | `SCRP_M:+24V` | `18 AWG` (`12.0 A`) | `2.50 A` / `F7 5.0 A` | Cyan (Switched Scraper) · 1.0 mm^2 insulated ferrule + IP67 2-pin | STO-gated under-deck solid-waste scraper supply; 0 V whenever deck occupied. |
| `W-D02-14` | `NET-D02-ACT2` | `SCRP_M:0V` | `TB4:4` | `PSU1:0V_BUS` | `18 AWG` (`12.0 A`) | `2.50 A` / `F7 5.0 A` | Dark Blue (Actuator 0V) · 1.0 mm^2 insulated ferrule | Drip-loop before entering dry side wiring channel. |
| `W-D02-15` | `NET-D02-THERM` | `KSAFE1:34` | `TB4:5` | `TFUSE1:IN` | `16 AWG` (`16.0 A`) | `6.50 A` / `F8 10.0 A` | Crimson (Heater Feed) · 1.5 mm^2 high-temp PTFE ferrule + ceramic crimp | Feeds series 40 C mechanical bimetallic cutoff clamped directly to wash manifold. |
| `W-D02-16` | `NET-D02-ACT3` | `TFUSE1:OUT` | `TB4:5` | `WASH_V:+24V_HEATER_SOL` | `16 AWG` (`16.0 A`) | `6.50 A` / `F8 10.0 A` | Crimson/White (Thermal-Gated) · 1.5 mm^2 high-temp PTFE ferrule + IP67 2-pin | Strictly downstream of TFUSE1; mechanical bimetallic open kills 140 W heater <= 40 C. |
| `W-D02-17` | `NET-D02-ACT3` | `WASH_V:0V` | `TB4:6` | `PSU1:0V_BUS` | `16 AWG` (`16.0 A`) | `6.50 A` / `F8 10.0 A` | Dark Blue (Actuator 0V) · 1.5 mm^2 high-temp PTFE ferrule | Route inside silicone sleeve above sloped sump pan rim. |
| `W-D02-18` | `NET-D02-CMD` | `MCU1:OPTO_TX` | `TB2:6` | `BELT_M:EN_PWM_IN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate Gray (Shielded Twisted Pair) · 0.34 mm^2 insulated ferrule + JST-XH | Non-safety 5 V LPS command only; zero connection to KSAFE1 or TB3 STO channels. |

## 3. Mechanical Linkage & Preload Schedule

| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |
|---|---|---|---|---|---|---|
| `LK-D02-01` | `NET-D02-PASS` | `BELT_M -> SPR_BRK` | 8.0 N*m electromagnetic spring-applied fail-safe brake keyed onto rear Ø20 mm 304 SS drive shaft | 0.30 mm air gap energized; 8.0 N*m holding torque at 0 V (21.6 mm analytical stop from 0.45 m/s) | `TS-D02-02` / `FJ-D02-01` | Verify shaft locks solid by hand at 0 V and halts <= 50.0 mm on CTP-03 mains plug pull. |

## 4. Pre-Power Multimeter Safety Gates

| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |
|---|---|---|---|---|
| **PPG-D02-01** | Mains-to-SELV & Chassis Isolation Check (Power OFF) | Calibrated multimeter (Ohm / continuity mode, AC cord unplugged) | Measure resistance between TB1:1/TB1:2 (AC-L/N) and TB2:1/TB2:2 (+24 V / 0 V SELV) and aluminum chassis. | Open circuit (> 10 MOhm); zero continuity between mains AC and SELV or chassis. |
| **PPG-D02-02** | Zero MCU1-to-KSAFE1 Wiring Isolation Proof | Multimeter continuity + visual wire-tag trace | Verify zero continuity between MCU1 outputs (TB2:6 / W-D02-18) and KSAFE1 terminals A1, A2, S11, S12, S21, S22. | Open circuit (> 1 MOhm); MCU1 has zero electrical path to energize or bypass KSAFE1. |
| **PPG-D02-03** | Dual-Channel OCC1 & PAW1 NC Interlock Open-on-Trip Check | Multimeter continuity across TB3:1-TB3:2 (Ch1) and TB3:1-TB3:4 (Ch2) | Confirm < 1.0 Ohm closed when unloaded; place 5.0 kg ballast on deck (OCC1) and press E-stop/apron (PAW1) individually. | Both Ch1 and Ch2 open cleanly (> 1 MOhm) under 5.0 kg deck ballast or E-stop/apron trip. |
| **PPG-D02-04** | Series 40 C Mechanical TFUSE1 Continuity & Non-Bypass Audit | Multimeter continuity + physical trace of W-D02-15/W-D02-16 | Unplug TFUSE1 quick-disconnect and check continuity from TB4:5 (KSAFE1:34) to WASH_V:+24V. | Open circuit when TFUSE1 is lifted; confirms rinse heater cannot bypass mechanical thermal cutoff. |
| **PPG-D02-05** | Fuse Rating & Polarity Pre-Energization Audit | Visual inspection + multimeter diode/ohm check across TB2/TB4 | Verify F1=5A, F2=15A, F3=3A, F4=0.5A, F5=1A, F6=10A, F7=5A, F8=10A seated and > 100 Ohm between +24V and 0V rails. | All 8 branch fuses match schedule and zero dead-short on +24 V SELV or switched actuator buses. |

## 5. Step-by-Step Assembly Sequence (8 Stages)

### Stage 1 (`STG-D02-01`): Chassis Skirts, Sloped 304 SS Sump Pan & Rev C Under-Belt Rail Frame

- **DXF Plates:** `d02_side_chassis_plate.dxf`, `d02_sump_drip_pan.dxf`
- **Desktop-FDM STLs:** `d02_underbelt_glide_rail_clip.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D02-01** (`20x` M6x20 ISO 7380 A4-70 stainless + serrated flanged locknuts @ **`6.5 N·m`**)
- **Tolerance Checks:** **TS-D02-06** (nom `31.000 mm`, WC `[25.000, 37.000] mm`)

1. Inspect both 6 mm 6061-T6 side chassis skirts (d02_side_chassis_plate.dxf) for clean 1118.0 mm-spaced Ø47 mm H7 drum bores and Y=-64 (Z=34..118 mm) drawer cutout.
2. Bolt skirts to the 2 mm 304 SS sloped sump pan (d02_sump_drip_pan.dxf) and Rev C full-width rail crossbars (648 mm span at X=-420, +550) using FJ-D02-01 M6x20 A4 hardware torqued to 6.5 N*m.
3. Mount the 6x d02_underbelt_glide_rail_clip saddles along twin longitudinal rails (Y=+/-93.35 mm, 186.7 mm clear span) and verify overall width <= 720 mm (+9 mm hardware) clears a 760 mm doorway (TS-D02-06).

### Stage 2 (`STG-D02-02`): 6204-2RS Drum Rollers, 29 Perforated Slats & Forward Suction Baffle

- **DXF Plates:** `d02_perforated_slat_profile.dxf`
- **Tolerance Checks:** **TS-D02-02** (nom `0.018 mm`, WC `[0.000, 0.036] mm`); **TS-D02-01** (nom `3.000 mm`, WC `[2.550, 3.450] mm`)

1. Slip-fit 4x waterproof 6204-2RS bearings into the unilateral H7 Ø47 mm chassis bores (0.000..+0.036 mm fit, TS-D02-02) and seat external stainless circlips.
2. Install the 4 mm stainless under-deck forward suction baffle (X=-120..+555 mm, Z=222..226 mm) so 55 CFM negative pressure focuses strictly on the 8 rear relief slats.
3. Fit Ø20 mm 304 SS shafts, 8.0 N*m fail-safe spring brake (LK-D02-01), 24 V belt drive, and 29 POM-C drainage slats; verify every inter-slat gap <= 3.0 mm nominal (<= 3.45 mm WC, TS-D02-01).

### Stage 3 (`STG-D02-03`): Under-Deck Scraper Bar, Wash/Air-Knife Manifold & 80 mm Waste Drawer

- **DXF Plates:** `d02_scraper_blade_bar.dxf`
- **Desktop-FDM STLs:** `d02_wash_nozzle_manifold_block.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D02-04** (`8x` M5x14 ISO 7380 A4-70 stainless + nyloc nuts @ **`3.5 N·m`**)
- **Tolerance Checks:** **TS-D02-03** (nom `1.200 mm`, WC `[0.550, 1.850] mm`); **TS-D02-04** (nom `2.000 mm`, WC `[1.300, 2.700] mm`)

1. Clamp the Shore-60A silicone wiper lip onto d02_scraper_blade_bar.dxf using FJ-D02-04 M5x14 A4 hardware at 3.5 N*m and adjust slotted mounts for 1.20 mm preload against return slats at Z=167 mm (TS-D02-03).
2. Install 2x d02_wash_nozzle_manifold_block assemblies beneath the belt return path with 40 C mechanical bimetallic TFUSE1 thermally bonded to the heater block.
3. Seat the 80 mm HDPE dual-compartment waste drawer on stainless slides at Rev C datum Z=36..116 mm inside the Z=34..118 mm bay (2.00 mm top/bottom clearance, TS-D02-04).

### Stage 4 (`STG-D02-04`): Rear Carbon Plenum, 55 CFM Radial Impeller & 1.8 kg Carbon Bed

- **DXF Plates:** `d02_carbon_baffle_plate.dxf`
- **Desktop-FDM STLs:** `d02_radial_impeller_176mm.stl`
- **Tolerance Checks:** **TS-D02-05** (nom `6.000 mm`, WC `[5.100, 6.900] mm`)

1. Bolt d02_carbon_baffle_plate.dxf (Ø188 mm intake port) to the rear plenum box with closed-cell EPDM perimeter gasket.
2. Mount the balanced PETG-CF d02_radial_impeller_176mm on the 24 V brushless blower shaft and spin by hand to verify 6.00 mm radial tip clearance (5.10..6.90 mm WC, TS-D02-05).
3. Load the 1.8 kg pelletized activated-carbon bed (340 x 220 x 48 mm, 0.138 s EBCT) + washable mesh pre-filter cartridge.

### Stage 5 (`STG-D02-05`): Perimeter Stanchions, Stepped Splash Guards & Rear Anti-Tip Anchors

- **DXF Plates:** `d02_splash_guard_panel.dxf`
- **Desktop-FDM STLs:** `d02_load_cell_isolation_mount.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D02-02** (`16x` M6x20 ISO 7380 A4-70 stainless + A4 fender washers @ **`6.0 N·m`**); **FJ-D02-03** (`16x` M6x20 ISO 7380 A4-70 + EPDM bonded sealing washers @ **`2.8 N·m`**); **FJ-D02-05** (`4x` M8x60 A4-70 structural stud/masonry anchors + M6 chassis bolts @ **`12.0 N·m`**)

1. Install the 4x splash-shielded d02_load_cell_isolation_mount corner feet housing OCC1 deck load-cell safety switches.
2. Torque perimeter 28 mm stanchions & upper guard rails to side skirts using FJ-D02-02 M6x20 A4 hardware at 6.0 N*m.
3. Fasten both stepped 6 mm polycarbonate splash guards (d02_splash_guard_panel.dxf) with EPDM bonded washers using FJ-D02-03 at 2.8 N*m (avoid over-torquing polycarbonate).
4. Anchor ASTM-F2057 rear wall anti-tip brackets using FJ-D02-05 M8x60 A4 structural anchors at 12.0 N*m prior to any static proof loading.

### Stage 6 (`STG-D02-06`): DIN Rail Enclosure, TB1-TB4 Terminal Strips, IEC Class II PSU & KSAFE1

1. Mount IP54 rear electrical enclosure completely outside and above the washdown splash plane with downward cable-gland drip loops.
2. Snap TB1 (barriered AC mains), TB2 (24 V SELV main), TB3 (red STO safety), TB4 (sky-blue switched actuators), IEC Class II 24 V 12 A SELV PSU, and force-guided KSAFE1 relay onto 35 mm DIN rail.
3. Install clear polycarbonate touch-safe barrier over TB1 mains terminals and affix qualified-review AC shock warning label.

### Stage 7 (`STG-D02-07`): Point-to-Point Harness Termination (W-D02-01..W-D02-18) & Ferrule Tug Test

1. Crimp color-coded UL 1015/2464 wires W-D02-01 through W-D02-18 with properly sized bootlace ferrules (high-temp PTFE ferrules on W-D02-15..17) and perform a firm 20 N tug check on every terminal.
2. Keep red STO harness (W-D02-07..10) routed in dedicated conduit separated from 120 V AC mains (TB1) and 5 V non-safety logic (W-D02-18).
3. Verify W-D02-16 feeds WASH_V strictly from TFUSE1:OUT and confirm MCU1 connects exclusively to TB2:6 -> BELT_M:EN_PWM_IN (zero KSAFE1 access).

### Stage 8 (`STG-D02-08`): Pre-Power Multimeter Gates (PPG-D02-01..05) & Unmanned CTP-01..CTP-06 Qualification

1. With AC cord unplugged, pass all 5 Pre-Power Multimeter Safety Gates (PPG-D02-01 through PPG-D02-05) and record readings.
2. Energize via residential GFCI outlet only after qualified owner inspection; verify 24.0 V DC on TB2 and 0.0 V on TB4 while 5.0 kg dummy ballast rests on deck.
3. Execute unmanned CTP-01 through CTP-06 using docs/D02_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.build_manual --check
```
