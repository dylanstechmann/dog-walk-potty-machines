# D03 Step-by-Step Build & Wiring Harness Manual (`rev_c` / Rev C)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/d03/build-manual.json`](../machines/d03/build-manual.json) pending owner review.

> **Safety Warning:** QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and wall-stud French-cleat anchors carry structural load—both require qualified review before energization or loading. All deck/dock circuits run strictly at <= 24 V DC SELV.

- **Power Architecture:** `120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 8 A (192 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel OCC1/STOW1 Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1`
- **Electrical Wires:** **`60`** · **Mechanical Linkages:** **`5`** · **Assembly Stages:** **`7`**
- **Printable Qualification Runbook:** [`D03_SHOP_CHECKLIST.md`](D03_SHOP_CHECKLIST.md)

![D03 Harness & Linkage Diagram](manuals/d03_harness_diagram.svg)

## Electrical Parts to Buy

Each part is listed once. Check the relays, the main fuse and the thermal cutoff against [the buying notes](SAFETY_SCHEMATICS_AND_SUB_BOMS.md#4-buying-the-electrical-parts) before ordering. NO means normally open, and NC normally closed.

| Part | What to Buy | Rating | Qty |
|---|---|---|---:|
| `AC_GFCI` | 120 V AC power cord with a GFCI plug | at least 5 A at 120 V AC | 1 |
| `PSU1` | IEC Class II power supply with a 24 V DC SELV output | at least 8 A at 24 V DC | 1 |
| `F1-F7` | DIN-rail fuse holders with fuses. F1 is on 120 V AC, the rest on 24 V DC | F1 5 A, F2 10 A, F3 3 A, F4 0.5 A, F5 1 A, F6 5 A, F7 8 A | 7 |
| `TB1-TB4` | DIN-rail terminals, plus a 0 V bridge bar for TB4 | TB1 2, TB2 36, TB3 17, TB4 5 | 60 |
| `KEST1` | Dual-channel force-guided E-stop relay with a monitored manual start | 3 NO + 1 NC contacts; at least 10 A on 13-14 at 24 V DC; status output for 0.01 A, on while the contacts are closed | 1 |
| `RST1` | Reset button that springs back when released | 1 NO contact | 1 |
| `KSAFE1` | Dual-channel force-guided safety relay with a start loop and a start delay | 2 NO + 1 NC contacts; at least 1.9 A on 13-14, 6.3 A on 23-24 at 24 V DC; status output for 0.01 A, on while the contacts are closed; start delay at least 1000 ms | 1 |
| `OCC1` | Sprung deck switches, each on an aluminum angle, with a pointed plunger, two NC contacts and an adjustable spring: four under the potty dock and four under the belt | 2 NC contacts; opens within 1 mm of travel at 0.4 kg (potty dock) or 0.6 kg (belt) more than the deck's own weight | 8 |
| `PAW1` | Set: one latching E-stop button and one covered apron reed switch, each dual-NC | 2 NC contacts | 1 |
| `STOW1` | Positive-opening 3NC+1NO fold switch at the deck hinge | 1 NO + 3 NC contacts | 1 |
| `TFUSE1` | Bimetallic thermal cutoff that stays open after a trip | at least 6.3 A at 24 V DC; opens by 40 °C | 1 |
| `TEMP1` | 10 kΩ NTC thermistor on the rinse heater, accurate to 0.5 °C at 36 °C | — | 1 |
| `MCU1` | Controller board with an isolated 24 V to 5 V converter, and an optocoupler for every signal to or from the 24 V side | draws at most 0.25 A at 24 V DC | 1 |
| `KCMD1-KCMD2` | IEC 61810-3 Class A force-guided relays that sense every command, block restarts in series, and report NO EDM contacts to MCU1 | 1 NO + 1 NC contacts | 2 |
| `GATE_M` | Rotary drum gearmotor with an enable input | draws at most 1.5 A at 24 V DC | 1 |
| `MIST_V` | Normally closed mist valve and its heater, switched by an enable input | draws at most 5 A at 24 V DC | 1 |
| `FAN1` | 40 CFM brushless blower | draws at most 0.9 A at 24 V DC | 1 |
| `LED1` | LED panel light for a status-wire or EDM fault | draws at most 0.02 A at 5 V DC | 1 |

- **Already in the weight estimate:** `PSU1`, `KSAFE1`, `FAN1` in `wall_cabinet_psu_sto_and_blower`. The other parts here are not counted.
- **Not in this table:** the enclosure, DIN rail, wire, ferrules and connectors. Section 2 gives each wire's gauge and color, but no lengths.

## 1. DIN Rail Terminal Block Map (`TB1`–`TB4`)

| Block | Domain | Voltage Rating | Color Code | Terminals |
|---|---|---|---|---|
| **TB1** | `DOM-SUPPLY` | 120 V AC GFCI-protected upstream only -> F1 5 A DIN fuse holder -> IEC Class II 192 W PSU | Gray / Barriered AC Cover | `TB1:1` (AC-L (via F1 5 A DIN fuse holder)), `TB1:2` (AC-N (return to GFCI cord)) |
| **TB2** | `DOM-SUPPLY` | 24 V DC SELV (UL 62368-1 ES1, 8 A / 192 W max) + isolated < 100 VA UL Class 2 / LPS 5 V buck | Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS) | `TB2:1` (+24 V Main Power Bus (via F2 10 A DIN fuse)), `TB2:2` (0 V SELV Star-Point Bus (16 AWG trunk from TB4:0V bar)), `TB2:3` (+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)), `TB2:4` (0 V KSAFE1 Relay Coil Return A2), `TB2:5` (+24 V Continuous 40 CFM Carbon Tower Blower (via F3 3 A DIN fuse)), `TB2:6` (0 V Continuous Blower Return), `TB2:7` (+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)), `TB2:8` (0 V Isolated 5 V LPS Buck Return), `TB2:9` (Isolated Optocoupled MCU1 -> GATE_M EN Signal Pair (non-safety)), `TB2:10` (KCMD1 Coil Supply, On While Any MCU1 Command Is On), `TB2:11` (KCMD1 Coil Return), `TB2:12` (KCMD2 Coil Supply, On While Any MCU1 Command Is On), `TB2:13` (KCMD2 Coil Return), `TB2:14` (+24 V Main Feed After KEST1), `TB2:15` (+24 V KEST1 Supply A1 (via F5 1 A DIN fuse)), `TB2:16` (0 V KEST1 Supply Return A2), `TB2:17` (+24 V for the Deck Signal (via F4 0.5 A)), `TB2:18` (+24 V for the Deck-Up Signal (via F4 0.5 A)), `TB2:19` (+24 V for KEST1 NC Aux 41 (via F4 0.5 A)), `TB2:20` (+24 V for KSAFE1 NC Aux 41 (via F4 0.5 A)), `TB2:21` (+24 V for KCMD1 Forcibly-Guided NO EDM 33 (via F4 0.5 A)), `TB2:22` (+24 V for KCMD2 Forcibly-Guided NO EDM 33 (via F4 0.5 A)), `TB2:23` (Isolated Optocoupled MCU1 -> MIST_V EN Signal Pair (non-safety)), `TB2:24` (Rinse Heater Temperature), `TB2:25` (Rinse Heater Temperature 0 V), `TB2:26` (Fault Light +5 V), `TB2:27` (Fault Light 0 V), `TB2:28` (KEST1 Status), `TB2:29` (KSAFE1 Status), `TB2:30` (KEST1 Complementary NC Status), `TB2:31` (KSAFE1 Complementary NC Status), `TB2:32` (Deck Is Down), `TB2:33` (Deck Is Up (Complementary NO)), `TB2:34` (KCMD1 Forcibly-Guided NO EDM Readback), `TB2:35` (KCMD2 Forcibly-Guided NO EDM Readback), `TB2:36` (0 V Return of the Status Optocouplers) |
| **TB3** | `DOM-STO` | 24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1) | Crimson / Safety Red | `TB3:1` (STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)), `TB3:2` (STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)), `TB3:3` (STO Ch1 Monitor Return (STOW1:CH1_NC_OUT -> KSAFE1:S12)), `TB3:4` (STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)), `TB3:5` (STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)), `TB3:6` (STO Ch2 Monitor Return (STOW1:CH2_NC_OUT -> KSAFE1:S22)), `TB3:7` (KSAFE1 Start Loop Out (KSAFE1:Y1 -> KCMD1:11 NC)), `TB3:8` (KSAFE1 Start Loop Mid-Series (KCMD1:12 -> KCMD2:11 NC)), `TB3:9` (KSAFE1 Start Loop Return (KCMD2:12 -> KSAFE1:Y2)), `TB3:10` (E-Stop Ch1 Out (KEST1:S11 -> PAW1:CH1_NC_IN)), `TB3:11` (E-Stop Ch1 Return (PAW1:CH1_NC_OUT -> KEST1:S12)), `TB3:12` (E-Stop Ch2 Out (KEST1:S21 -> PAW1:CH2_NC_IN)), `TB3:13` (E-Stop Ch2 Return (PAW1:CH2_NC_OUT -> KEST1:S22)), `TB3:14` (Reset Loop Out (KEST1:S33 -> RST1:NO_IN)), `TB3:15` (Reset Loop Return (RST1:NO_OUT -> KEST1:S34)), `TB3:16` (STO Ch1 Fold Switch Link (KEST1:24 -> STOW1:CH1_NC_IN)), `TB3:17` (STO Ch2 Fold Switch Link (KEST1:34 -> STOW1:CH2_NC_IN)) |
| **TB4** | `DOM-ACT` | 24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1, PAW1 or STOW1 opens) | Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged) | `TB4:1` (Switched Rotary Gate +24 V (via F6 5 A DIN fuse)), `TB4:2` (Rotary Gate 0 V Return (bridged to TB4 0 V comb bar)), `TB4:3` (Switched Mist-Rinse Feed Upstream of TFUSE1 ONLY (via F7 8 A DIN fuse)), `TB4:4` (Thermal-Gated Mist-Rinse Supply Strictly Downstream of TFUSE1:OUT), `TB4:5` (Mist-Rinse Heater/Valve 0 V Return (bridged to TB4 0 V comb bar)) |

## 2. Point-to-Point Wiring Harness Schedule (`W-D03-01`–`W-D03-60`)

Every wire enforces **`ampacity >= 1.25×` circuit max current** AND **`ampacity >=` upstream branch fuse**, no `MCU1` wire on `TB3` or on a safety relay other than its status output, and `MIST_V` strictly downstream of `TFUSE1`.

| Wire ID | Net ID | From | Via | To | AWG (Ampacity) | Max I / Fuse | Color & Termination | Routing Note |
|---|---|---|---|---|---|---:|---|---|
| `W-D03-01` | `NET-D03-PWR` | `AC_GFCI:L` | `TB1:1` | `PSU1:AC_L` | `16 AWG` (`16.0 A`) | `1.80 A` / `F1 5.0 A` | Black (AC Hot) · Insulated bootlace ferrule | Barriered AC channel in upper wall cabinet; qualified review required |
| `W-D03-02` | `NET-D03-PWR` | `PSU1:AC_N` | `TB1:2` | `AC_GFCI:N` | `16 AWG` (`16.0 A`) | `1.80 A` / `F1 5.0 A` | White (AC Neutral) · Insulated bootlace ferrule | Paired in strain-relieved upper cabinet grommet |
| `W-D03-03` | `NET-D03-PWR` | `PSU1:+24V` | `TB2:1` | `KEST1:13` | `16 AWG` (`16.0 A`) | `8.00 A` / `F2 10.0 A` | Amber (+24 V SELV) · Bootlace ferrule | 192 W SELV main feed via F2 10 A DIN fuse into KEST1, which carries every actuator. KEST1:13/14 needs two series contacts rated >= 10 A at 24 V DC |
| `W-D03-04` | `NET-D03-PWR` | `TB4:0V_BAR` | `TB2:2` | `PSU1:0V` | `16 AWG` (`16.0 A`) | `8.00 A` / `F2 10.0 A` | Dark Blue (0 V SELV) · Bootlace ferrule | Star-point 0 V trunk from TB4 bridged comb bar back to PSU1 0 V |
| `W-D03-05` | `NET-D03-PWR` | `PSU1:+24V` | `TB2:3` | `KSAFE1:A1` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Amber/White (+24 V Coil) · Bootlace ferrule | Dedicated KSAFE1 A1 relay coil power via F5 1 A DIN fuse (separate from S11/S21) |
| `W-D03-06` | `NET-D03-PWR` | `KSAFE1:A2` | `TB2:4` | `PSU1:0V` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Blue/White (0 V Coil) · Bootlace ferrule | Dedicated KSAFE1 A2 relay coil return |
| `W-D03-07` | `NET-D03-FAN` | `PSU1:+24V` | `TB2:5` | `FAN1:+24V` | `18 AWG` (`12.0 A`) | `0.90 A` / `F3 3.0 A` | Green (+24 V Odor Rail) · Bootlace ferrule + IP65 plug | Unswitched continuous 40 CFM vertical carbon tower blower feed (19 W) |
| `W-D03-08` | `NET-D03-FAN` | `FAN1:0V` | `TB2:6` | `PSU1:0V` | `18 AWG` (`12.0 A`) | `0.90 A` / `F3 3.0 A` | Green/Black (0 V Odor) · Bootlace ferrule + IP65 plug | Continuous 40 CFM blower return |
| `W-D03-09` | `NET-D03-OCC` | `KSAFE1:S11` | `TB3:1` | `OCC1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red (STO Ch1) · Bootlace ferrule + IP67 M8 | Dual-channel STO Ch1 pulse out to OCC1 deck occupancy NC switch |
| `W-D03-10` | `NET-D03-OCC` | `OCC1:CH1_NC_OUT` | `TB3:2` | `KEST1:23` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Orange (STO Ch1 Mid) · Bootlace ferrule | Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open |
| `W-D03-11` | `NET-D03-FOLD` | `STOW1:CH1_NC_OUT` | `TB3:3` | `KSAFE1:S12` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/White (STO Ch1 Ret) · Bootlace ferrule + hinge flex loop | STO Ch1 monitor return from the fold switch strictly to KSAFE1:S12 (zero MCU1 tap) |
| `W-D03-12` | `NET-D03-OCC` | `KSAFE1:S21` | `TB3:4` | `OCC1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Black (STO Ch2) · Bootlace ferrule + IP67 M8 | Independent STO Ch2 pulse out to redundant OCC1 Ch2 NC switch |
| `W-D03-13` | `NET-D03-OCC` | `OCC1:CH2_NC_OUT` | `TB3:5` | `KEST1:33` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Yellow (STO Ch2 Mid) · Bootlace ferrule | Series Ch2 link from OCC1 Ch2 into a second KEST1 NO contact |
| `W-D03-14` | `NET-D03-FOLD` | `STOW1:CH2_NC_OUT` | `TB3:6` | `KSAFE1:S22` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Blue (STO Ch2 Ret) · Bootlace ferrule + hinge flex loop | STO Ch2 cross-fault monitored return from the fold switch to KSAFE1:S22 |
| `W-D03-15` | `NET-D03-ACT1` | `KSAFE1:14` | `TB4:1` | `GATE_M:+24V` | `18 AWG` (`12.0 A`) | `1.50 A` / `F6 5.0 A` | Sky Blue (Switched Gate) · Bootlace ferrule + IP65 plug | STO-gated 24 V rotary odor-drum gearmotor supply (32 W peak) |
| `W-D03-16` | `NET-D03-ACT1` | `GATE_M:0V` | `TB4:2` | `TB4:0V_BAR` | `18 AWG` (`12.0 A`) | `1.50 A` / `F6 5.0 A` | Dark Blue (0 V Gate) · Bootlace ferrule | Rotary drum gearmotor 0 V return to TB4 bridged 0 V comb bar |
| `W-D03-17` | `NET-D03-THERM` | `KSAFE1:24` | `TB4:3` | `TFUSE1:IN` | `16 AWG` (`16.0 A`) | `5.00 A` / `F7 8.0 A` | Red/Sky (Switched Mist Pre-TFUSE) · High-temp PTFE crimp ferrule | Upstream of 40 C mechanical bimetallic TFUSE1 ONLY (disjoint from TB4:4) |
| `W-D03-18` | `NET-D03-ACT2` | `TFUSE1:OUT` | `TB4:4` | `MIST_V:+24V` | `16 AWG` (`16.0 A`) | `5.00 A` / `F7 8.0 A` | Orange (Thermal-Protected Mist) · High-temp PTFE crimp + IP67 plug | Strictly downstream of TFUSE1:OUT on isolated TB4:4 feeding 115 W mist heater/valve |
| `W-D03-19` | `NET-D03-ACT2` | `MIST_V:0V` | `TB4:5` | `TB4:0V_BAR` | `16 AWG` (`16.0 A`) | `5.00 A` / `F7 8.0 A` | Dark Blue (0 V Mist) · High-temp PTFE crimp ferrule | Mist-rinse 0 V return to TB4 bridged 0 V comb bar |
| `W-D03-20` | `NET-D03-CMD` | `PSU1:+24V` | `TB2:7` | `MCU1:5V_BUCK_IN` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray (+24V->5V LPS Buck) · Bootlace ferrule | Isolated < 100 VA UL Class 2 / LPS buck feed powering non-safety MCU1 |
| `W-D03-21` | `NET-D03-CMD` | `MCU1:5V_BUCK_0V` | `TB2:8` | `PSU1:0V` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray/Black (0 V LPS Buck) · Bootlace ferrule | Isolated 5 V LPS buck return |
| `W-D03-22` | `NET-D03-CMD` | `MCU1:OPTO_TX` | `TB2:9` | `GATE_M:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/White (Opto Non-Safety) · Shielded twisted pair + ferrule | Optocoupled non-safety phase enable to GATE_M; zero KSAFE1/TB3 access |
| `W-D03-23` | `NET-D03-SENSE` | `MCU1:CMD_ANY` | `TB2:10` | `KCMD1:A1` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Yellow (Command Sense 1) · Shielded twisted pair + ferrule | Diode-OR 1 of every MCU1 command output, taken after the drivers |
| `W-D03-24` | `NET-D03-SENSE` | `KCMD1:A2` | `TB2:11` | `MCU1:CMD_0V` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Blue (Command Sense 1 0 V) · Shielded twisted pair + ferrule | The KCMD1 coil stays isolated from its contacts on TB3 |
| `W-D03-25` | `NET-D03-SENSE2` | `MCU1:CMD_ANY2` | `TB2:12` | `KCMD2:A1` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Orange (Command Sense 2) · Shielded twisted pair + ferrule | Independent diode-OR 2 of every MCU1 command output, taken after the drivers |
| `W-D03-26` | `NET-D03-SENSE2` | `KCMD2:A2` | `TB2:13` | `MCU1:CMD_0V2` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Green (Command Sense 2 0 V) · Shielded twisted pair + ferrule | The KCMD2 coil stays isolated from its contacts on TB3 |
| `W-D03-27` | `NET-D03-INH1` | `KSAFE1:Y1` | `TB3:7` | `KCMD1:11` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink (KSAFE1 Start Loop) · Bootlace ferrule + IP67 M8 | KCMD1 opens this start loop while any command is on |
| `W-D03-28` | `NET-D03-INH1` | `KCMD1:12` | `TB3:8` | `KCMD2:11` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/White (KSAFE1 Start Loop Mid) · Bootlace ferrule + IP67 M8 | Series link from KCMD1 into KCMD2 so a single welded NC contact still blocks restart |
| `W-D03-29` | `NET-D03-INH1B` | `KCMD2:12` | `TB3:9` | `KSAFE1:Y2` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/Gray (KSAFE1 Start Loop Ret) · Bootlace ferrule + IP67 M8 | KSAFE1 can close only while both KCMD1 and KCMD2 NC contacts are closed |
| `W-D03-30` | `NET-D03-EFEED1` | `KEST1:14` | `TB2:14` | `KSAFE1:13/23` | `16 AWG` (`16.0 A`) | `8.00 A` / `F2 10.0 A` | Amber/Black (+24 V After KEST1) · Bootlace ferrule | Feeds the KSAFE1 NO commons. Dead whenever KEST1 is open |
| `W-D03-31` | `NET-D03-PWR` | `PSU1:+24V` | `TB2:15` | `KEST1:A1` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Amber/Red (KEST1 Supply) · Bootlace ferrule | Shares F5 with the KSAFE1 coil |
| `W-D03-32` | `NET-D03-PWR` | `KEST1:A2` | `TB2:16` | `PSU1:0V` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Blue/Black (KEST1 Supply 0 V) · Bootlace ferrule | KEST1 supply return |
| `W-D03-33` | `NET-D03-INT2` | `KEST1:S11` | `TB3:10` | `PAW1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow (E-Stop Ch1) · Bootlace ferrule + IP67 M8 | E-stop Ch1 out to PAW1 |
| `W-D03-34` | `NET-D03-INT2` | `PAW1:CH1_NC_OUT` | `TB3:11` | `KEST1:S12` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow/White (E-Stop Ch1 Ret) · Bootlace ferrule + IP67 M8 | E-stop Ch1 return, with no MCU1 tap |
| `W-D03-35` | `NET-D03-INT2` | `KEST1:S21` | `TB3:12` | `PAW1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow/Black (E-Stop Ch2) · Bootlace ferrule + IP67 M8 | E-stop Ch2 out to the second PAW1 contact |
| `W-D03-36` | `NET-D03-INT2` | `PAW1:CH2_NC_OUT` | `TB3:13` | `KEST1:S22` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow/Blue (E-Stop Ch2 Ret) · Bootlace ferrule + IP67 M8 | E-stop Ch2 return, cross-fault monitored |
| `W-D03-37` | `NET-D03-RST` | `KEST1:S33` | `TB3:14` | `RST1:NO_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/Black (Reset Loop) · Bootlace ferrule + IP67 M8 | Monitored reset. KEST1 closes as RST1 is let go, not as it is pressed |
| `W-D03-38` | `NET-D03-RST` | `RST1:NO_OUT` | `TB3:15` | `KEST1:S34` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/Blue (Reset Loop Ret) · Bootlace ferrule + IP67 M8 | Mount RST1 where the whole deck is in view |
| `W-D03-39` | `NET-D03-EFEED1` | `KEST1:24` | `TB3:16` | `STOW1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Brown (Fold Switch Ch1) · Bootlace ferrule + hinge flex loop | STOW1 opens this loop as the deck lifts, so KSAFE1 cannot run a wash with the deck up |
| `W-D03-40` | `NET-D03-EFEED1` | `KEST1:34` | `TB3:17` | `STOW1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Gray (Fold Switch Ch2) · Bootlace ferrule + hinge flex loop | Second channel of the same fold interlock |
| `W-D03-41` | `NET-D03-DECK` | `PSU1:+24V` | `TB2:17` | `STOW1:AUX_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Red (Deck Signal +24 V) · Bootlace ferrule + hinge flex loop | Feeds the third (NC) STOW1 contact alone |
| `W-D03-42` | `NET-D03-DECK` | `PSU1:+24V` | `TB2:18` | `STOW1:AUX_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Brown (Deck Up Signal +24 V) · Bootlace ferrule + hinge flex loop | Feeds the fourth (NO) STOW1 contact alone |
| `W-D03-43` | `NET-D03-KEST` | `PSU1:+24V` | `TB2:19` | `KEST1:41` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Yellow/Red (KEST1 NC Aux +24 V) · Shielded twisted pair + ferrule | Feeds the potential-free KEST1:41-42 NC auxiliary contact alone (separate from safety contacts) |
| `W-D03-44` | `NET-D03-KSAFE` | `PSU1:+24V` | `TB2:20` | `KSAFE1:41` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Pink/Red (KSAFE1 NC Aux +24 V) · Shielded twisted pair + ferrule | Feeds the potential-free KSAFE1:41-42 NC auxiliary contact alone (separate from safety contacts) |
| `W-D03-45` | `NET-D03-EDM1` | `PSU1:+24V` | `TB2:21` | `KCMD1:33` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Slate/Red (KCMD1 EDM NO +24 V) · Shielded twisted pair + ferrule | Feeds the mechanically linked KCMD1:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts) |
| `W-D03-46` | `NET-D03-EDM2` | `PSU1:+24V` | `TB2:22` | `KCMD2:33` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Slate/White (KCMD2 EDM NO +24 V) · Shielded twisted pair + ferrule | Feeds the mechanically linked KCMD2:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts) |
| `W-D03-47` | `NET-D03-CMD2` | `MCU1:OPTO_TX2` | `TB2:23` | `MIST_V:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/Yellow (Opto Non-Safety 2) · Shielded twisted pair + ferrule | Optocoupled non-safety enable to MIST_V. KCMD1 and KCMD2 sense this command too |
| `W-D03-48` | `NET-D03-TEMP` | `TEMP1:SIG` | `TB2:24` | `MCU1:TEMP_IN` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Red (Heater Temperature) · Shielded twisted pair + ferrule | MCU1 must switch the heater off if this reads open or shorted |
| `W-D03-49` | `NET-D03-TEMP` | `TEMP1:0V` | `TB2:25` | `MCU1:TEMP_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Blue (Heater Temperature 0 V) · Shielded twisted pair + ferrule | TEMP1 and TFUSE1 share no wire, so either still works if the other fails |
| `W-D03-50` | `NET-D03-FAULT` | `MCU1:LED_OUT` | `TB2:26` | `LED1:+5V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Violet (Fault Light) · Shielded twisted pair + ferrule | Drives the light only. Neither KCMD1 nor KCMD2 senses it, so a lit fault light cannot block a restart |
| `W-D03-51` | `NET-D03-FAULT` | `LED1:0V` | `TB2:27` | `MCU1:LED_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Black (Fault Light 0 V) · Shielded twisted pair + ferrule | Fault light return |
| `W-D03-52` | `NET-D03-KEST` | `KEST1:Y32` | `TB2:28` | `MCU1:KEST_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F5 1.0 A` | Gray/Yellow (KEST1 Status) · Shielded twisted pair + ferrule | On while KEST1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D03-53` | `NET-D03-KSAFE` | `KSAFE1:Y32` | `TB2:29` | `MCU1:KSAFE_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F5 1.0 A` | Gray/Pink (KSAFE1 Status) · Shielded twisted pair + ferrule | On while KSAFE1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D03-54` | `NET-D03-KEST` | `KEST1:42` | `TB2:30` | `MCU1:KEST_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Yellow/Black (KEST1 NC Aux) · Shielded twisted pair + ferrule | On while KEST1 is open. Must stay opposite KEST1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D03-55` | `NET-D03-KSAFE` | `KSAFE1:42` | `TB2:31` | `MCU1:KSAFE_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Pink/Black (KSAFE1 NC Aux) · Shielded twisted pair + ferrule | On while KSAFE1 is open. Must stay opposite KSAFE1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D03-56` | `NET-D03-DECK` | `STOW1:AUX_NC_OUT` | `TB2:32` | `MCU1:STOW_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Orange (Deck Signal) · Bootlace ferrule + hinge flex loop | The contact opens as the deck lifts, so a broken wire reads as a lifted deck |
| `W-D03-57` | `NET-D03-DECK` | `STOW1:AUX_NO_OUT` | `TB2:33` | `MCU1:STOW_UP_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Violet (Deck Up Signal) · Bootlace ferrule + hinge flex loop | Closes as the deck lifts. Must stay opposite STOW1:AUX_NC_OUT; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D03-58` | `NET-D03-EDM1` | `KCMD1:34` | `TB2:34` | `MCU1:KCMD1_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Slate (KCMD1 EDM NO) · Shielded twisted pair + ferrule | High while KCMD1 is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within 50 ms |
| `W-D03-59` | `NET-D03-EDM2` | `KCMD2:34` | `TB2:35` | `MCU1:KCMD2_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Slate/Black (KCMD2 EDM NO) · Shielded twisted pair + ferrule | High while KCMD2 is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within 50 ms |
| `W-D03-60` | `NET-D03-KEST` | `MCU1:STAT_0V` | `TB2:36` | `PSU1:0V` | `22 AWG` (`5.0 A`) | `0.08 A` / `F5 1.0 A` | Gray/Black (Status 0 V) · Shielded twisted pair + ferrule | Joins the 24 V side only. The MCU1 5 V side stays isolated from it |

## 3. Mechanical Linkage & Preload Schedule

| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |
|---|---|---|---|---|---|---|
| `LK-D03-01` | `NET-D03-PASS` | `STOW1 -> STRUT1` | Twin 300 N pull-type gas springs above the deck, on outboard M8 ball studs (Y=+/-320 mm, clear of splash wings; cabinet stud at X=-280, Z=550 mm and deck stud at X=78, Z=177 mm). They turn the deck about its Ø12 mm hardened shaft at X=-58, Z=152 mm (28 mm from rail rear edge matching DXF) | 0.015..0.065 mm bronze bushing running fit; 2 mm between the deck rails' R36 ends and the fixed rails. The springs lift with 86.0 N*m against the deck's 75.2 N*m, at <= 45 deg/s (35.3 deg/s simulated peak) | `TS-D03-02` / `FJ-D03-03` | Swing both splash wings in, unlatch the deck, stand clear and let it fold itself through 88 deg: <= 45 deg/s. It is fastest as it lands on the two rubber buffers, which should give about 2.3 mm. Then push it down at the front edge, which should take about 62 N at most. |
| `LK-D03-02` | `NET-D03-PASS` | `STOW1 -> STRUT1` | PETG-CF positive-opening hinge cam bracket (d03_stow_interlock_cam_bracket) actuating dual-channel STOW1 NC switch at hinge line | 2.80 mm nominal plunger overtravel (1.90..3.70 mm WC); breaks both NC contacts within <= 5 deg deck lift | `TS-D03-03` / `FJ-D03-02` | Lift deck front edge 10 mm off floor latch; multimeter confirms open circuit on both TB3:16 to 3 and TB3:17 to 6. |
| `LK-D03-03` | `NET-D03-PASS` | `STRUT1 -> STRUT1` | Twin positive mechanical floor-latch detent guides (d03_fold_latch_detent_housing) locking deck level during walk and upright when folded | Folded, the deck's feet reach 757 mm from the wall. The cabinet alone is 280 mm deep | `TS-D03-03` / `FJ-D03-02` | Confirm positive audible latch click in both deployed (0 deg) and stowed (+88 deg) postures. |
| `LK-D03-04` | `NET-D03-PASS` | `STRUT1 -> STRUT1` | Twin 6 mm 6061-T6 interlocking French-cleat wall bars (d03_french_cleat_wall_bar) bolted into two 16 in (406.4 mm) structural wood studs | 24x9 mm horizontal M8 slots absorb +/-3.5 mm framing wander (3.5..11.5 mm WC); 8x M8x75 lag bolts (7.4x pullout SF) | `TS-D03-04` / `FJ-D03-01` | Verify solid wood-stud embedment (never drywall toggles) and torque FJ-D03-01 to 14.0 N*m before hanging cabinet. |
| `LK-D03-05` | `NET-D03-PASS` | `STRUT1 -> STRUT1` | Two splash wings on 450 mm stainless piano hinges (pins at X=-135, Y=+/-279.5 mm). Each swings in behind the deck. Out, its front edge rests at two heights against a stop on the deck rail, held by a 60 N magnet | A 76 N lean bends a wing 7.7 mm at most and pulls 40 N on its magnet (calculated). Swung in, the wings stand 13 mm behind the folded deck (7.4 mm at worst) | `TS-D03-06` / `FJ-D03-05` | Swing the wings in, in either order, and fold the deck by hand: nothing may touch. Then swing one wing out and unlatch the deck: it must stay down. Latch it again before that wing goes back in, because an unlatched deck comes up by itself as soon as both wings are clear. |

## 4. Pre-Power Multimeter Safety Gates

| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |
|---|---|---|---|---|
| **PPG-D03-01** | 16 in Structural Wall-Stud French-Cleat Anchor Verification | Electronic stud finder + calibrated torque wrench (14.0 N*m) | Confirm all 8x M8x75 lag bolts engage solid wood framing studs at 406.4 mm centers (never hollow drywall) and upper/lower cleats seat flush. | All 8 lag bolts seated at 14.0 N*m in verified structural studs with zero drywall deflection. |
| **PPG-D03-02** | AC Mains Isolation & Upper-Cabinet Barrier Check (Unplugged) | True-RMS multimeter (continuity & Megaohm range) | With GFCI cord unplugged, verify clear polycarbonate barrier over TB1, > 10 MOhm between TB1 AC pins and TB2/TB3/TB4 24 V SELV rails. | Open circuit (> 10 MOhm) between mains AC and all 24 V SELV terminals. |
| **PPG-D03-03** | Dual-Channel OCC1, PAW1 and STOW1 Open-on-Trip Check | Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, for PAW1 at TB3:10-11 and TB3:12-13, and for STOW1 at TB3:16 to 3, TB3:17 to 6, TB2:17 to 32 and TB2:18 to 33 | With F4 temporarily removed for the TB2 STOW1 auxiliary checks, confirm < 1.0 Ohm at each NC pair and open at STOW1:AUX_NO (TB2:18 to 33: > 1 kOhm landed at TB2, where optocouplers and the buck input return to 0 V; > 1 MOhm with its TB2 wires lifted) with the deck empty and floor-latched. Then press each corner of the potty dock and the belt down on its own (OCC1, 8 corners), trigger the apron and the E-stop (PAW1), and lift the deck 10 mm (STOW1), one at a time, then re-seat F4. | Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm). Lifting the deck 10 mm opens STOW1:AUX_NC (> 1 kOhm landed at TB2; > 1 MOhm with its TB2 wires lifted) and closes STOW1:AUX_NO (< 1.0 Ohm), telling MCU1 the deck state as a complementary pair. |
| **PPG-D03-04** | Isolated TB4:3/4 40 C Mechanical TFUSE1 Series Proof | Multimeter continuity across TB4:3 -> TFUSE1 -> TB4:4 -> MIST_V:+24V | Disconnect TFUSE1:OUT spade and verify infinite resistance (OL) between TB4:3 and TB4:4/MIST_V:+24V (zero bypass jumper). | Removing TFUSE1 completely isolates MIST_V heater/valve supply. |
| **PPG-D03-05** | Fuse Rating & Polarity Pre-Energization Audit | Visual inspection + multimeter ohm check across TB2/TB4 | Verify F1=5A, F2=10A, F3=3A, F4=0.5A, F5=1A, F6=5A, F7=8A seated and > 100 Ohm between +24 V and 0 V rails. | All 7 branch fuses match schedule and zero dead-short on +24 V SELV or DOM-ACT buses. |
| **PPG-D03-06** | Reset Button, Series KCMD1/KCMD2 & NC Aux Contacts (Power OFF) | Multimeter continuity at TB2 and TB3 | Press RST1 and let it go while reading TB3:14-15. Read the KCMD1 contacts at TB3:7-8 and KCMD2 contacts at TB3:8-9 (verifying each opens independently when its coil is energized on bench), then their coils at TB2:10-11 and TB2:12-13 against TB3. With F4 temporarily removed (so PSU1:+24V and F5 cannot bridge the NC auxiliary or EDM supply terminals to the relay rails driving TB3), read the complementary NC auxiliary contacts of KEST1 (TB2:19 to 30), KSAFE1 (TB2:20 to 31) and the forcibly-guided NO EDM contacts of KCMD1 (TB2:21 to 34), KCMD2 (TB2:22 to 35) unpowered and against TB3 (confirming each EDM NO pair closes < 1.0 Ohm when its coil is energized on bench), then re-seat F4. | RST1 conducts only while pressed. Both KCMD1 and KCMD2 NC contacts are closed (< 1.0 Ohm) in series and isolated from both coils (> 1 MOhm). Each relay NC auxiliary contact conducts (< 1.0 Ohm) while unpowered, each KCMD1/KCMD2 NO EDM contact reads open unpowered (> 1 kOhm landed at TB2, where optocouplers and the buck input return to 0 V; > 1 MOhm with its TB2 wires lifted) and closes (< 1.0 Ohm) when energized, and none has a direct connection to TB3 (> 1 kOhm landed at TB2; > 1 MOhm lifted). |
| **PPG-D03-07** | MCU1 Can Read the Relays but Not Switch Them | Multimeter continuity at TB2, TB3 and the relay terminals | With F4 removed (so the 24 V logic supply cannot bridge closed NC status contacts back to KEST1:13 through PSU1), read each MCU1 signal terminal (TB2:9-13, 23-35) against all of TB3, then against the safety contacts of KEST1 and KSAFE1. Leave out TB2:7-8, 36, which belong to the 24 V supply. Re-seat F4 afterward. | No direct connection (> 1 kOhm) anywhere. The Y32, NC aux and KCMD1/KCMD2 NO EDM status outputs reach MCU1 at TB2:28-31, 34-35 and go nowhere else. |

## 5. Step-by-Step Assembly Sequence (7 Stages)

### Stage 1 (`STG-D03-01`): 16 in Wall-Stud French Cleats & 18 mm Sealed Baltic Birch Wall Cabinet

- **DXF Plates:** `d03_french_cleat_wall_bar.dxf`, `d03_wall_cabinet_side_panel.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D03-01** (`8x` M8x75 structural wood-stud lag bolts + fender washers @ **`14.0 N·m`**); **FJ-D03-04** (`8x` M6x20 ISO 7380 A4-70 + brass threaded wood inserts @ **`5.5 N·m`**)
- **Tolerance Checks:** **TS-D03-04** (nom `7.500 mm`, WC `[3.500, 11.500] mm`)

1. Locate two solid structural wall studs on 406.4 mm (16 in) centers and lag-bolt both 6 mm 6061-T6 French cleats (d03_french_cleat_wall_bar.dxf) via FJ-D03-01 (8x M8x75 @ 14.0 N*m), confirming 24 mm slots center cleanly on stud framing (TS-D03-04, LK-D03-04).
2. Assemble the 18 mm marine-sealed Baltic birch wall cabinet side panels (d03_wall_cabinet_side_panel.dxf) with brass threaded inserts using FJ-D03-04 (M6x20 @ 5.5 N*m).
3. Hang cabinet carcass onto wall cleats and check that its face stands 280 mm from the wall.

### Stage 2 (`STG-D03-02`): Hinged 726 mm Fold-Deck Rails, Belt on Its Own Side Plates, Ø12 mm Pivot Shaft & Lift Springs

- **DXF Plates:** `d03_fold_deck_side_rail.dxf`, `d03_belt_side_plate.dxf`
- **Desktop-FDM STLs:** `d03_fold_latch_detent_housing.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D03-02** (`4x` M8x30 ISO 7380 A4-70 stainless + nyloc nuts @ **`12.0 N·m`**); **FJ-D03-03** (`4x` M8 hardened 13 mm ball studs + A4 flanged locknuts @ **`10.0 N·m`**); **FJ-D03-07** (`16x` M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts @ **`4.5 N·m`**)
- **Tolerance Checks:** **TS-D03-02** (nom `0.040 mm`, WC `[0.015, 0.065] mm`); **TS-D03-01** (nom `3.100 mm`, WC `[2.650, 3.550] mm`)

1. Press flanged SAE 841 bronze bushings into both 6 mm 6061-T6 d03_fold_deck_side_rail.dxf hinge bores at X=-58, Z=152 mm (28 mm from rear rail edge) and join the rails with the front bumper.
2. Bolt 4 aluminum angles, 25 x 25 x 5 mm and 20 mm long, inside the deck rails at their pairs of Ø5.5 mm holes, ledge on top, with two M5 bolts each (FJ-D03-07 @ 4.5 N*m). Screw a deck switch (OCC1) on each: four for the belt.
3. Build the belt on its two side plates (d03_belt_side_plate.dxf): 6202-2RS rollers on Ø15 mm shafts, POM-C edge tracks, center support rib (220 mm clear span, SF=4.45x), both roller hoods, a 12 mm block over each deck switch, a 549 x 20 x 3 mm aluminum strip on the blocks along each side to cover the slot beside the belt, and 34 beveled TPE-birch slats, which close the loop with 1.8 mm of slack (<= 3.10 mm nom / <= 3.55 mm WC gap, TS-D03-01).
4. Lower the belt onto its four deck switches. Mark where their plungers touch, and drill a dimple 1.5 mm deep at each mark to stop it sliding. Press each corner down by 1 mm: nothing but the switches may touch the belt.
5. Screw the two 1.5 mm stainless clips to the bumper, 2.9 mm above the front ends of the belt side plates. They keep the belt in its seat while the deck folds.
6. Fit the Ø12 mm hardened pivot shaft (0.015..0.065 mm WC fit, TS-D03-02) through both deck rails, the rear hood's two cheeks and both fixed hinge brackets, secured via FJ-D03-02 at 12.0 N*m. With the deck down, it must not touch the cheeks.
7. Mount twin 300 N pull-type gas springs (STRUT1) on outboard Y=+/-320 mm M8 ball studs, rod end at the deck, using FJ-D03-03 at 10.0 N*m (LK-D03-01). Ordinary push-type struts would hold the deck down. Then bolt both d03_fold_latch_detent_housing guides (LK-D03-03).

### Stage 3 (`STG-D03-03`): Rear Potty Dock Relief Grate, Rotary Drum & Compact Mist-Rinse Manifold

- **DXF Plates:** `d03_dock_tray.dxf`, `d03_relief_grate_compact.dxf`
- **Desktop-FDM STLs:** `d03_compact_mist_nozzle_block.stl`

1. Bolt 4 aluminum angles, 25 x 25 x 5 mm and 22 mm long, inside the fixed rails, centred at X=-335 and X=-145 mm with the ledge 30.5 mm below the tray, ledge on top, with two M5 bolts each (FJ-D03-07 @ 4.5 N*m). Screw a deck switch (OCC1) on each: four for the potty dock.
2. Seat the 24 V rotary odor-drum gearmotor (GATE_M) and sealed slide-out waste/urine cassette beneath the grate.
3. Mount d03_compact_mist_nozzle_block (5-port teardrop gallery, zero supports) with 40 C mechanical bimetallic TFUSE1 thermally bonded to the compact mist heater block.
4. Weld the 304 SS stiffeners under the tray (d03_dock_tray.dxf): 3 mm strips 19 mm deep along both sides and the rear, a 14 x 9 mm bar between its window and the spray slot, and 6 strips, 2 mm thick and 12 mm deep, across the window from front to back, 61 mm apart and level with the tray's top. The 6 strips hold up the grate's bars. The front 28 mm of each is only 10 mm deep, to clear the wash bar.
5. Lay the 3 mm 304 SS relief grate (d03_relief_grate_compact.dxf) on four dowels in the tray and screw the cowl to the tray's front edge. Together they are the potty dock.
6. Lower the potty dock onto its four deck switches. Mark where their plungers touch, and drill a dimple 1.5 mm deep at each mark to stop it sliding. Press each corner down by 1 mm: nothing but the switches may touch the potty dock.

### Stage 4 (`STG-D03-04`): Upper Cabinet 40 CFM Vertical Carbon Tower & Ø190 mm Radial Impeller

- **DXF Plates:** `d03_carbon_tower_baffle.dxf`
- **Desktop-FDM STLs:** `d03_40cfm_radial_impeller_190mm.stl`
- **Tolerance Checks:** **TS-D03-05** (nom `7.000 mm`, WC `[6.050, 7.950] mm`)

1. Fasten d03_carbon_tower_baffle.dxf (Ø204 mm intake port) across the upper cabinet vertical scrubber plenum with closed-cell EPDM perimeter seal.
2. Mount the PETG-CF d03_40cfm_radial_impeller_190mm onto the 24 V brushless blower shaft and spin by hand to verify 7.00 mm radial tip clearance (6.05..7.95 mm WC, TS-D03-05).
3. Install the 1.4 kg refillable vertical activated-carbon canister (280 x 200 x 52 mm, 0.154 s EBCT, 0.477 m/s relief-grate draw).

### Stage 5 (`STG-D03-05`): STOW1 Positive-Opening Hinge Cam & Swing-In Splash Wings

- **DXF Plates:** `d03_splash_pane_and_wing.dxf`
- **Desktop-FDM STLs:** `d03_stow_interlock_cam_bracket.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D03-05** (`32x` M4x16 ISO 7380 A4-70 into rivet nuts in the posts and a 3 mm backing strip on the wings @ **`1.5 N·m`**); **FJ-D03-06** (`4x` M8x60 ISO 4014 A4-70 + washers + nyloc nuts @ **`12.0 N·m`**)
- **Tolerance Checks:** **TS-D03-03** (nom `2.800 mm`, WC `[1.900, 3.700] mm`); **TS-D03-06** (nom `13.000 mm`, WC `[7.400, 18.600] mm`); **TS-D03-07** (nom `3.500 mm`, WC `[3.000, 4.000] mm`)

1. Bolt d03_stow_interlock_cam_bracket to the hinge pivot gusset and adjust the positive-opening dual-NC STOW1 switch for 2.80 mm nominal overtravel when floor-latched (1.90..3.70 mm WC, TS-D03-03; LK-D03-02).
2. Lower each splash-pane frame's post 70 mm into its slot in the fixed rail, cross-bolt it with FJ-D03-06 at 12.0 N*m and screw its top rail to the cabinet face. Fold the deck by hand to 88 deg: both rails must meet their rubber buffers together, and the deck must clear the fixed rails, the cowl, the hinge cables and the lift springs.
3. Cut each 740 x 500 mm polycarbonate sheet (d03_splash_pane_and_wing.dxf) along its 3 mm slot. Fix the rear pane to its frame on 1 mm EPDM tape, 2.5 mm from the cabinet. Screw the edge tubes along the outside of the wing's bottom and front edges.
4. Join pane and wing with the 450 mm piano hinge on the inside, using FJ-D03-05 at 1.5 N*m, with the 20 x 3 mm backing strip behind the wing's leaf. The wing's bottom edge must clear the fixed rail by 3.0 to 4.0 mm (TS-D03-07).
5. Screw the hinge flap to the potty dock's cowl, level with the relief grate. It has to rest on the deck's rounded nose, carry a paw across the groove, bend up as the deck folds and drop flat again by itself.
6. Bolt the wing stops and glue the soft edge strips to the deck rails. Then check both wings and the fold (LK-D03-05, TS-D03-06).

### Stage 6 (`STG-D03-06`): Upper Cabinet IP54 DIN Rail (TB1-TB4), 192 W SELV PSU & 60-Wire Harness

1. Mount IP54 electrical sub-bay in upper wall cabinet above the mist-rinse splash plane with TB1 (barriered AC), TB2 (24 V SELV/LPS), TB3 (red STO), TB4 (sky-blue DOM-ACT), 192 W IEC Class II PSU, KEST1, KSAFE1, KCMD1 and KCMD2.
2. Mount the PAW1 E-stop button on the outside of a cabinet side panel, clear of the folded deck, and RST1 where the whole deck is in view, with LED1 beside it.
3. Wire the eight deck switches in series: one contact of each between TB3:1 and TB3:2, the other between TB3:4 and TB3:5.
4. Shim the deck switches until nothing rocks. With the deck clean and dry, stand 0.4 kg on each corner of the potty dock and 0.6 kg on each corner of the belt, one corner at a time. Turn that corner's spring until its switch just opens, after 1 mm of travel at most. It must close again when the weight comes off.
5. Terminate all 60 UL 1015/2464 wires (W-D03-01..W-D03-60) with ferrules and perform 20 N tug tests, keeping every TB3 safety loop isolated from MCU1 (TB2:7-13 and 23-36) and TFUSE1 isolated across TB4:3/4.
6. Route the eight STOW1 hinge wires (W-D03-11, 14, 39, 40, 41, 42, 56 and 57) and the cable from the belt's four deck switches with generous bend radius (> 8x cable OD) clear of the Ø12 mm pivot shaft pinch zone.

### Stage 7 (`STG-D03-07`): Pre-Power Multimeter Gates (PPG-D03-01..07) & Unmanned CTP-01..CTP-06

1. With AC cord unplugged, pass all 7 Pre-Power Safety Gates (PPG-D03-01 through PPG-D03-07) including 16 in wall-stud anchor verification.
2. Energize via GFCI outlet only after qualified owner review; verify 24.0 V on TB2:1 and 0.0 V on TB4 until RST1 is pressed and let go, then 0.0 V on TB4 whenever 5.0 kg ballast sits on deck, PAW1/E-stop trips OR the deck unlatches.
3. Before every test, press each corner of the deck down on its own: KSAFE1 has to drop each time. Nothing else finds a deck switch that sticks closed.
4. Execute unmanned CTP-01 through CTP-06 using docs/D03_SHOP_CHECKLIST.md (strictly <= 26 kg small/medium envelope, 39.0 kg proof load, zero live dogs).

## 6. What the MCU1 Software Must Do

[The reference code](../src/dog_machines/wash_controller.py) covers all of this but the heater and the light, and [a check](../src/dog_machines/wash_sweep.py) tries every order of events on it, including open and shorted status wires. It has never run on a controller. The times are guesses until a bench test sets them. The relays have to keep a dog safe without it.

- **Power-up.** Run nothing until `KEST1` and `KSAFE1` have read open at the same time. One that never does has a wire jammed on. After a restart in mid-use, that means pressing the E-stop and `RST1`.
- **Paired status wires.** Read both the `Y32` output and the NC auxiliary contact of `KEST1` and `KSAFE1` plus the NC and NO contacts of `STOW1`. If a pair reads the same (both high or both low), switch every output off immediately; if the mismatch lasts `50 ms` past contact stagger, latch a wire fault, forget any pending wash, light `LED1`, and run nothing until power is cycled.
- **Command-relay EDM.** Read the forcibly-guided NO contact (`33-34`) of `KCMD1` and `KCMD2` against whether any load command is on. While idle, refuse to start a load if either NO contact reads high; while commanding a load, both must close within `50 ms`. Any EDM mismatch lasting `50 ms` (such as a dormant welded NC contact, broken coil/diode-OR, or stuck-ON driver) latches a fault, lights `LED1`, and holds every load off until power is cycled.
- **Visit.** Count one when `KSAFE1` has read open for `5 s` while `KEST1` reads closed and `STOW1` shows the deck down. A reset opens `KSAFE1` for only about 1 s.
- **Wash.** After a visit, wait until `KSAFE1` has read closed for `10 s`. Then run one wash: `GATE_M` for `5 s`, then `MIST_V` for `20 s`. Never run the two steps together.
- **Interruption.** If `KSAFE1` opens during a wash, switch every command off. Run the whole wash again after the next wait.
- **No surprise washes.** Forget the visit if `KEST1` opens, the deck comes up or the power fails.
- **Heater.** Switch it off at `36 °C`, and whenever `TEMP1` reads open or shorted.
- **Fault light.** Light `LED1` whenever a paired status-wire or EDM fault is latched; the controller runs nothing until power is cycled.

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.build_manual --check
```
