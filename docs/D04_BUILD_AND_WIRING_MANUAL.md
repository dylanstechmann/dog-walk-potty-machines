# D04 Step-by-Step Build & Wiring Harness Manual (`rev_c` / Rev C)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/d04/build-manual.json`](../machines/d04/build-manual.json) pending owner review.

> **Safety Warning:** QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All booth deck and wash circuits operate strictly at <= 24 V DC SELV.

- **Power Architecture:** `120 V AC GFCI -> 6 A fuse -> IEC Class II 24 V DC 12 A (288 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel OCC1 Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1 + Fail-Open Rooftop LOUV1 (Tier B)`
- **Electrical Wires:** **`54`** · **Mechanical Linkages:** **`4`** · **Assembly Stages:** **`7`**
- **Printable Qualification Runbook:** [`D04_SHOP_CHECKLIST.md`](D04_SHOP_CHECKLIST.md)

![D04 Harness & Linkage Diagram](manuals/d04_harness_diagram.svg)

## Electrical Parts to Buy

Each part is listed once. Check the relays, the main fuse and the thermal cutoff against [the buying notes](SAFETY_SCHEMATICS_AND_SUB_BOMS.md#4-buying-the-electrical-parts) before ordering. NO means normally open, and NC normally closed.

| Part | What to Buy | Rating | Qty |
|---|---|---|---:|
| `AC_GFCI` | 120 V AC power cord with a GFCI plug | at least 6 A at 120 V AC | 1 |
| `PSU1` | IEC Class II power supply with a 24 V DC SELV output | at least 12 A at 24 V DC | 1 |
| `F1-F7` | DIN-rail fuse holders with fuses. F1 is on 120 V AC, the rest on 24 V DC | F1 6 A, F2 15 A, F3 4 A, F4 0.5 A, F5 1 A, F6 5 A, F7 10 A | 7 |
| `TB1-TB4` | DIN-rail terminals, plus a 0 V bridge bar for TB4 | TB1 2, TB2 32, TB3 15, TB4 5 | 54 |
| `KEST1` | Dual-channel force-guided E-stop relay with a monitored manual start | 3 NO + 1 NC contacts; at least 12.5 A on 13-14 at 24 V DC; status output for 0.01 A, on while the contacts are closed | 1 |
| `RST1` | Reset button that springs back when released | 1 NO contact | 1 |
| `KSAFE1` | Dual-channel force-guided safety relay with a start loop and a start delay | 2 NO + 1 NC contacts; at least 2.3 A on 13-14, 9.4 A on 23-24 at 24 V DC; status output for 0.01 A, on while the contacts are closed; start delay at least 1000 ms | 1 |
| `OCC1` | Set: sprung deck switches, each on an aluminum angle, with a pointed plunger, two NC contacts and an adjustable spring: four under the potty dock and four under the belt, and one portal light beam with two safety outputs | 2 NC contacts; opens within 1 mm of travel at 0.4 kg (potty dock) or 0.6 kg (belt) more than the deck's own weight | 1 |
| `PORT1` | Latching E-stop button beside the open portal | 2 NC contacts | 1 |
| `TFUSE1` | Bimetallic thermal cutoff that stays open after a trip | at least 9.4 A at 24 V DC; opens by 40 °C | 1 |
| `TEMP1` | 10 kΩ NTC thermistor on the rinse heater, accurate to 0.5 °C at 36 °C | — | 1 |
| `MCU1` | Controller board with an isolated 24 V to 5 V converter, and an optocoupler for every signal to or from the 24 V side | draws at most 0.25 A at 24 V DC | 1 |
| `KCMD1-KCMD2` | IEC 61810-3 Class A force-guided relays that sense every command, block restarts in series, and report NO EDM contacts to MCU1 | 1 NO + 1 NC contacts | 2 |
| `GATE_M` | Rotary drum gearmotor with an enable input | draws at most 1.8 A at 24 V DC | 1 |
| `WASH_V` | Normally closed wash valves and the rinse and breeze heater, switched by an enable input | draws at most 7.5 A at 24 V DC | 1 |
| `FAN1` | 80 CFM brushless blower | draws at most 2 A at 24 V DC | 1 |
| `LED1` | LED panel light for a status-wire or EDM fault | draws at most 0.02 A at 5 V DC | 1 |

- **Already in the weight estimate:** `PSU1`, `KSAFE1`, `FAN1` in `high_flow_80cfm_drive_and_sto_psu`. The other parts here are not counted.
- **Not in this table:** the enclosure, DIN rail, wire, ferrules and connectors. Section 2 gives each wire's gauge and color, but no lengths.

## 1. DIN Rail Terminal Block Map (`TB1`–`TB4`)

| Block | Domain | Voltage Rating | Color Code | Terminals |
|---|---|---|---|---|
| **TB1** | `DOM-SUPPLY` | 120 V AC GFCI-protected upstream only -> F1 6 A DIN fuse holder -> IEC Class II 288 W PSU | Gray / Barriered AC Cover | `TB1:1` (AC-L (via F1 6 A DIN fuse holder)), `TB1:2` (AC-N (return to GFCI cord)) |
| **TB2** | `DOM-SUPPLY` | 24 V DC SELV (UL 62368-1 ES1, 12 A / 288 W max) + isolated < 100 VA UL Class 2 / LPS 5 V buck | Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS) | `TB2:1` (+24 V Main Power Bus (via F2 15 A DIN fuse, 14 AWG)), `TB2:2` (0 V SELV Star-Point Bus (14 AWG trunk from TB4:0V bar)), `TB2:3` (+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)), `TB2:4` (0 V KSAFE1 Relay Coil Return A2), `TB2:5` (+24 V Continuous 80 CFM Rooftop HEPA+Carbon Turret (via F3 4 A)), `TB2:6` (0 V Continuous Turret Blower Return), `TB2:7` (+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)), `TB2:8` (0 V Isolated 5 V LPS Buck Return), `TB2:9` (Isolated Optocoupled MCU1 -> GATE_M EN Signal Pair (non-safety)), `TB2:10` (KCMD1 Coil Supply, On While Any MCU1 Command Is On), `TB2:11` (KCMD1 Coil Return), `TB2:12` (KCMD2 Coil Supply, On While Any MCU1 Command Is On), `TB2:13` (KCMD2 Coil Return), `TB2:14` (+24 V Main Feed After KEST1), `TB2:15` (+24 V KEST1 Supply A1 (via F5 1 A DIN fuse)), `TB2:16` (0 V KEST1 Supply Return A2), `TB2:17` (+24 V for KEST1 NC Aux 41 (via F4 0.5 A)), `TB2:18` (+24 V for KSAFE1 NC Aux 41 (via F4 0.5 A)), `TB2:19` (+24 V for KCMD1 Forcibly-Guided NO EDM 33 (via F4 0.5 A)), `TB2:20` (+24 V for KCMD2 Forcibly-Guided NO EDM 33 (via F4 0.5 A)), `TB2:21` (Isolated Optocoupled MCU1 -> WASH_V EN Signal Pair (non-safety)), `TB2:22` (Rinse Heater Temperature), `TB2:23` (Rinse Heater Temperature 0 V), `TB2:24` (Fault Light +5 V), `TB2:25` (Fault Light 0 V), `TB2:26` (KEST1 Status), `TB2:27` (KSAFE1 Status), `TB2:28` (KEST1 Complementary NC Status), `TB2:29` (KSAFE1 Complementary NC Status), `TB2:30` (KCMD1 Forcibly-Guided NO EDM Readback), `TB2:31` (KCMD2 Forcibly-Guided NO EDM Readback), `TB2:32` (0 V Return of the Status Optocouplers) |
| **TB3** | `DOM-STO` | 24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1) | Crimson / Safety Red | `TB3:1` (STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)), `TB3:2` (STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)), `TB3:3` (STO Ch1 Monitor Return (KEST1:24 -> KSAFE1:S12)), `TB3:4` (STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)), `TB3:5` (STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)), `TB3:6` (STO Ch2 Monitor Return (KEST1:34 -> KSAFE1:S22)), `TB3:7` (KSAFE1 Start Loop Out (KSAFE1:Y1 -> KCMD1:11 NC)), `TB3:8` (KSAFE1 Start Loop Mid-Series (KCMD1:12 -> KCMD2:11 NC)), `TB3:9` (KSAFE1 Start Loop Return (KCMD2:12 -> KSAFE1:Y2)), `TB3:10` (E-Stop Ch1 Out (KEST1:S11 -> PORT1:CH1_NC_IN)), `TB3:11` (E-Stop Ch1 Return (PORT1:CH1_NC_OUT -> KEST1:S12)), `TB3:12` (E-Stop Ch2 Out (KEST1:S21 -> PORT1:CH2_NC_IN)), `TB3:13` (E-Stop Ch2 Return (PORT1:CH2_NC_OUT -> KEST1:S22)), `TB3:14` (Reset Loop Out (KEST1:S33 -> RST1:NO_IN)), `TB3:15` (Reset Loop Return (RST1:NO_OUT -> KEST1:S34)) |
| **TB4** | `DOM-ACT` | 24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1 or PORT1 opens) | Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged) | `TB4:1` (Switched Booth Rotary Drum Motor +24 V (via F6 5 A DIN fuse)), `TB4:2` (Booth Rotary Drum Motor 0 V Return (bridged to TB4 0 V bar)), `TB4:3` (Switched Wall/Grate Wash Feed Upstream of TFUSE1 ONLY (via F7 10 A)), `TB4:4` (Thermal-Gated Wash Supply Strictly Downstream of TFUSE1:OUT), `TB4:5` (Wall/Grate Wash Heater & Valve 0 V Return (bridged to TB4 0 V bar)) |

## 2. Point-to-Point Wiring Harness Schedule (`W-D04-01`–`W-D04-54`)

Every wire enforces **`ampacity >= 1.25×` circuit max current** AND **`ampacity >=` upstream branch fuse**, no `MCU1` wire on `TB3` or on a safety relay other than its status output, and `WASH_V` strictly downstream of `TFUSE1`.

| Wire ID | Net ID | From | Via | To | AWG (Ampacity) | Max I / Fuse | Color & Termination | Routing Note |
|---|---|---|---|---|---|---:|---|---|
| `W-D04-01` | `NET-D04-PWR` | `AC_GFCI:L` | `TB1:1` | `PSU1:AC_L` | `16 AWG` (`16.0 A`) | `2.80 A` / `F1 6.0 A` | Black (AC Hot) · Insulated bootlace ferrule | Barriered AC channel in lower plinth IP54 bay; qualified review required |
| `W-D04-02` | `NET-D04-PWR` | `PSU1:AC_N` | `TB1:2` | `AC_GFCI:N` | `16 AWG` (`16.0 A`) | `2.80 A` / `F1 6.0 A` | White (AC Neutral) · Insulated bootlace ferrule | Paired in strain-relieved rear bulkhead grommet |
| `W-D04-03` | `NET-D04-PWR` | `PSU1:+24V` | `TB2:1` | `KEST1:13` | `14 AWG` (`20.0 A`) | `10.00 A` / `F2 15.0 A` | Amber (+24 V SELV) · Bootlace ferrule | 288 W SELV main feed via F2 15 A DIN fuse into KEST1, which carries every actuator. KEST1:13/14 needs two series contacts rated >= 12.5 A at 24 V DC |
| `W-D04-04` | `NET-D04-PWR` | `TB4:0V_BAR` | `TB2:2` | `PSU1:0V` | `14 AWG` (`20.0 A`) | `10.00 A` / `F2 15.0 A` | Dark Blue (0 V SELV) · Bootlace ferrule | 14 AWG star-point 0 V trunk from TB4 comb bar back to PSU1 0 V |
| `W-D04-05` | `NET-D04-PWR` | `PSU1:+24V` | `TB2:3` | `KSAFE1:A1` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Amber/White (+24 V Coil) · Bootlace ferrule | Dedicated KSAFE1 A1 coil power via F5 1 A fuse (separate from S11/S21) |
| `W-D04-06` | `NET-D04-PWR` | `KSAFE1:A2` | `TB2:4` | `PSU1:0V` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Blue/White (0 V Coil) · Bootlace ferrule | Dedicated KSAFE1 A2 coil return |
| `W-D04-07` | `NET-D04-FAN` | `PSU1:+24V` | `TB2:5` | `FAN1:+24V` | `18 AWG` (`12.0 A`) | `2.00 A` / `F3 4.0 A` | Green (+24 V Turret Rail) · Bootlace ferrule + IP65 plug | Unswitched continuous 80 CFM rooftop HEPA+carbon turret blower feed (42 W) |
| `W-D04-08` | `NET-D04-FAN` | `FAN1:0V` | `TB2:6` | `PSU1:0V` | `18 AWG` (`12.0 A`) | `2.00 A` / `F3 4.0 A` | Green/Black (0 V Turret) · Bootlace ferrule + IP65 plug | Continuous 80 CFM turret blower return |
| `W-D04-09` | `NET-D04-OCC` | `KSAFE1:S11` | `TB3:1` | `OCC1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red (STO Ch1) · Bootlace ferrule + IP67 M8 | Dual-channel STO Ch1 pulse out to the deck switches + open-portal breakbeam |
| `W-D04-10` | `NET-D04-OCC` | `OCC1:CH1_NC_OUT` | `TB3:2` | `KEST1:23` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Orange (STO Ch1 Mid) · Bootlace ferrule | Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open |
| `W-D04-11` | `NET-D04-EFEED1` | `KEST1:24` | `TB3:3` | `KSAFE1:S12` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/White (STO Ch1 Ret) · Bootlace ferrule | STO Ch1 monitor return strictly to KSAFE1:S12 (zero MCU1 tap) |
| `W-D04-12` | `NET-D04-OCC` | `KSAFE1:S21` | `TB3:4` | `OCC1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Black (STO Ch2) · Bootlace ferrule + IP67 M8 | Independent STO Ch2 pulse out to redundant OCC1 Ch2 NC switch bank |
| `W-D04-13` | `NET-D04-OCC` | `OCC1:CH2_NC_OUT` | `TB3:5` | `KEST1:33` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Yellow (STO Ch2 Mid) · Bootlace ferrule | Series Ch2 link from OCC1 Ch2 into a second KEST1 NO contact |
| `W-D04-14` | `NET-D04-EFEED1` | `KEST1:34` | `TB3:6` | `KSAFE1:S22` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Red/Blue (STO Ch2 Ret) · Bootlace ferrule | STO Ch2 cross-fault monitored return to KSAFE1:S22 |
| `W-D04-15` | `NET-D04-ACT1` | `KSAFE1:14` | `TB4:1` | `GATE_M:+24V` | `18 AWG` (`12.0 A`) | `1.80 A` / `F6 5.0 A` | Sky Blue (Switched Gate) · Bootlace ferrule + IP65 plug | STO-gated 24 V booth rotary odor-drum gearmotor feed (38 W peak) |
| `W-D04-16` | `NET-D04-ACT1` | `GATE_M:0V` | `TB4:2` | `TB4:0V_BAR` | `18 AWG` (`12.0 A`) | `1.80 A` / `F6 5.0 A` | Dark Blue (0 V Gate) · Bootlace ferrule | Booth rotary drum 0 V return to TB4 bridged 0 V comb bar |
| `W-D04-17` | `NET-D04-THERM` | `KSAFE1:24` | `TB4:3` | `TFUSE1:IN` | `16 AWG` (`16.0 A`) | `7.50 A` / `F7 10.0 A` | Red/Sky (Switched Wash Pre-TFUSE) · High-temp PTFE crimp ferrule | Upstream of 40 C mechanical bimetallic TFUSE1 ONLY (disjoint from TB4:4) |
| `W-D04-18` | `NET-D04-ACT2` | `TFUSE1:OUT` | `TB4:4` | `WASH_V:+24V` | `16 AWG` (`16.0 A`) | `7.50 A` / `F7 10.0 A` | Orange (Thermal-Protected Wash) · High-temp PTFE crimp + IP67 plug | Strictly downstream of TFUSE1:OUT on isolated TB4:4 feeding 171 W wall/grate wash + breeze |
| `W-D04-19` | `NET-D04-ACT2` | `WASH_V:0V` | `TB4:5` | `TB4:0V_BAR` | `16 AWG` (`16.0 A`) | `7.50 A` / `F7 10.0 A` | Dark Blue (0 V Wash) · High-temp PTFE crimp ferrule | Wall/grate wash manifold 0 V return to TB4 bridged 0 V comb bar |
| `W-D04-20` | `NET-D04-CMD` | `PSU1:+24V` | `TB2:7` | `MCU1:5V_BUCK_IN` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray (+24V->5V LPS Buck) · Bootlace ferrule | Isolated < 100 VA UL Class 2 / LPS buck feed powering non-safety MCU1 |
| `W-D04-21` | `NET-D04-CMD` | `MCU1:5V_BUCK_0V` | `TB2:8` | `PSU1:0V` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray/Black (0 V LPS Buck) · Bootlace ferrule | Isolated 5 V LPS buck return |
| `W-D04-22` | `NET-D04-CMD` | `MCU1:OPTO_TX` | `TB2:9` | `GATE_M:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/White (Opto Non-Safety) · Shielded twisted pair + ferrule | Optocoupled non-safety phase enable to GATE_M; zero KSAFE1/TB3 access |
| `W-D04-23` | `NET-D04-SENSE` | `MCU1:CMD_ANY` | `TB2:10` | `KCMD1:A1` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Yellow (Command Sense 1) · Shielded twisted pair + ferrule | Diode-OR 1 of every MCU1 command output, taken after the drivers |
| `W-D04-24` | `NET-D04-SENSE` | `KCMD1:A2` | `TB2:11` | `MCU1:CMD_0V` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Blue (Command Sense 1 0 V) · Shielded twisted pair + ferrule | The KCMD1 coil stays isolated from its contacts on TB3 |
| `W-D04-25` | `NET-D04-SENSE2` | `MCU1:CMD_ANY2` | `TB2:12` | `KCMD2:A1` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Orange (Command Sense 2) · Shielded twisted pair + ferrule | Independent diode-OR 2 of every MCU1 command output, taken after the drivers |
| `W-D04-26` | `NET-D04-SENSE2` | `KCMD2:A2` | `TB2:13` | `MCU1:CMD_0V2` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Green (Command Sense 2 0 V) · Shielded twisted pair + ferrule | The KCMD2 coil stays isolated from its contacts on TB3 |
| `W-D04-27` | `NET-D04-INH1` | `KSAFE1:Y1` | `TB3:7` | `KCMD1:11` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink (KSAFE1 Start Loop) · Bootlace ferrule + IP67 M8 | KCMD1 opens this start loop while any command is on |
| `W-D04-28` | `NET-D04-INH1` | `KCMD1:12` | `TB3:8` | `KCMD2:11` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/White (KSAFE1 Start Loop Mid) · Bootlace ferrule + IP67 M8 | Series link from KCMD1 into KCMD2 so a single welded NC contact still blocks restart |
| `W-D04-29` | `NET-D04-INH1B` | `KCMD2:12` | `TB3:9` | `KSAFE1:Y2` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/Gray (KSAFE1 Start Loop Ret) · Bootlace ferrule + IP67 M8 | KSAFE1 can close only while both KCMD1 and KCMD2 NC contacts are closed |
| `W-D04-30` | `NET-D04-EFEED1` | `KEST1:14` | `TB2:14` | `KSAFE1:13/23` | `14 AWG` (`20.0 A`) | `10.00 A` / `F2 15.0 A` | Amber/Black (+24 V After KEST1) · Bootlace ferrule | Feeds the KSAFE1 NO commons. Dead whenever KEST1 is open |
| `W-D04-31` | `NET-D04-PWR` | `PSU1:+24V` | `TB2:15` | `KEST1:A1` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Amber/Red (KEST1 Supply) · Bootlace ferrule | Shares F5 with the KSAFE1 coil |
| `W-D04-32` | `NET-D04-PWR` | `KEST1:A2` | `TB2:16` | `PSU1:0V` | `20 AWG` (`7.5 A`) | `0.30 A` / `F5 1.0 A` | Blue/Black (KEST1 Supply 0 V) · Bootlace ferrule | KEST1 supply return |
| `W-D04-33` | `NET-D04-INT2` | `KEST1:S11` | `TB3:10` | `PORT1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow (E-Stop Ch1) · Bootlace ferrule + IP67 M8 | E-stop Ch1 out to PORT1 |
| `W-D04-34` | `NET-D04-INT2` | `PORT1:CH1_NC_OUT` | `TB3:11` | `KEST1:S12` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow/White (E-Stop Ch1 Ret) · Bootlace ferrule + IP67 M8 | E-stop Ch1 return, with no MCU1 tap |
| `W-D04-35` | `NET-D04-INT2` | `KEST1:S21` | `TB3:12` | `PORT1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow/Black (E-Stop Ch2) · Bootlace ferrule + IP67 M8 | E-stop Ch2 out to the second PORT1 contact |
| `W-D04-36` | `NET-D04-INT2` | `PORT1:CH2_NC_OUT` | `TB3:13` | `KEST1:S22` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Yellow/Blue (E-Stop Ch2 Ret) · Bootlace ferrule + IP67 M8 | E-stop Ch2 return, cross-fault monitored |
| `W-D04-37` | `NET-D04-RST` | `KEST1:S33` | `TB3:14` | `RST1:NO_IN` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/Black (Reset Loop) · Bootlace ferrule + IP67 M8 | Monitored reset. KEST1 closes as RST1 is let go, not as it is pressed |
| `W-D04-38` | `NET-D04-RST` | `RST1:NO_OUT` | `TB3:15` | `KEST1:S34` | `20 AWG` (`7.5 A`) | `0.15 A` / `F5 1.0 A` | Pink/Blue (Reset Loop Ret) · Bootlace ferrule + IP67 M8 | Mount RST1 where the whole deck is in view |
| `W-D04-39` | `NET-D04-KEST` | `PSU1:+24V` | `TB2:17` | `KEST1:41` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Yellow/Red (KEST1 NC Aux +24 V) · Shielded twisted pair + ferrule | Feeds the potential-free KEST1:41-42 NC auxiliary contact alone (separate from safety contacts) |
| `W-D04-40` | `NET-D04-KSAFE` | `PSU1:+24V` | `TB2:18` | `KSAFE1:41` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Pink/Red (KSAFE1 NC Aux +24 V) · Shielded twisted pair + ferrule | Feeds the potential-free KSAFE1:41-42 NC auxiliary contact alone (separate from safety contacts) |
| `W-D04-41` | `NET-D04-EDM1` | `PSU1:+24V` | `TB2:19` | `KCMD1:33` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Slate/Red (KCMD1 EDM NO +24 V) · Shielded twisted pair + ferrule | Feeds the mechanically linked KCMD1:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts) |
| `W-D04-42` | `NET-D04-EDM2` | `PSU1:+24V` | `TB2:20` | `KCMD2:33` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Slate/White (KCMD2 EDM NO +24 V) · Shielded twisted pair + ferrule | Feeds the mechanically linked KCMD2:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts) |
| `W-D04-43` | `NET-D04-CMD2` | `MCU1:OPTO_TX2` | `TB2:21` | `WASH_V:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/Yellow (Opto Non-Safety 2) · Shielded twisted pair + ferrule | Optocoupled non-safety enable to WASH_V. KCMD1 and KCMD2 sense this command too |
| `W-D04-44` | `NET-D04-TEMP` | `TEMP1:SIG` | `TB2:22` | `MCU1:TEMP_IN` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Red (Heater Temperature) · Shielded twisted pair + ferrule | MCU1 must switch the heater off if this reads open or shorted |
| `W-D04-45` | `NET-D04-TEMP` | `TEMP1:0V` | `TB2:23` | `MCU1:TEMP_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Blue (Heater Temperature 0 V) · Shielded twisted pair + ferrule | TEMP1 and TFUSE1 share no wire, so either still works if the other fails |
| `W-D04-46` | `NET-D04-FAULT` | `MCU1:LED_OUT` | `TB2:24` | `LED1:+5V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Violet (Fault Light) · Shielded twisted pair + ferrule | Drives the light only. Neither KCMD1 nor KCMD2 senses it, so a lit fault light cannot block a restart |
| `W-D04-47` | `NET-D04-FAULT` | `LED1:0V` | `TB2:25` | `MCU1:LED_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Black (Fault Light 0 V) · Shielded twisted pair + ferrule | Fault light return |
| `W-D04-48` | `NET-D04-KEST` | `KEST1:Y32` | `TB2:26` | `MCU1:KEST_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F5 1.0 A` | Gray/Yellow (KEST1 Status) · Shielded twisted pair + ferrule | On while KEST1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D04-49` | `NET-D04-KSAFE` | `KSAFE1:Y32` | `TB2:27` | `MCU1:KSAFE_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F5 1.0 A` | Gray/Pink (KSAFE1 Status) · Shielded twisted pair + ferrule | On while KSAFE1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D04-50` | `NET-D04-KEST` | `KEST1:42` | `TB2:28` | `MCU1:KEST_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Yellow/Black (KEST1 NC Aux) · Shielded twisted pair + ferrule | On while KEST1 is open. Must stay opposite KEST1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D04-51` | `NET-D04-KSAFE` | `KSAFE1:42` | `TB2:29` | `MCU1:KSAFE_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Pink/Black (KSAFE1 NC Aux) · Shielded twisted pair + ferrule | On while KSAFE1 is open. Must stay opposite KSAFE1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D04-52` | `NET-D04-EDM1` | `KCMD1:34` | `TB2:30` | `MCU1:KCMD1_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Slate (KCMD1 EDM NO) · Shielded twisted pair + ferrule | High while KCMD1 is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within 50 ms |
| `W-D04-53` | `NET-D04-EDM2` | `KCMD2:34` | `TB2:31` | `MCU1:KCMD2_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Slate/Black (KCMD2 EDM NO) · Shielded twisted pair + ferrule | High while KCMD2 is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within 50 ms |
| `W-D04-54` | `NET-D04-KEST` | `MCU1:STAT_0V` | `TB2:32` | `PSU1:0V` | `22 AWG` (`5.0 A`) | `0.06 A` / `F5 1.0 A` | Gray/Black (Status 0 V) · Shielded twisted pair + ferrule | Joins the 24 V side only. The MCU1 5 V side stays isolated from it |

## 3. Mechanical Linkage & Preload Schedule

| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |
|---|---|---|---|---|---|---|
| `LK-D04-01` | `NET-D04-PASS` | `FAN1 -> LOUV1` | Rooftop torsion-spring fail-open exhaust louver (LOUV1) mounted on twin d04_louver_fail_open_hinge_bracket clevises snapping 10->85 deg open on 80 CFM fan/AC power loss | 10.0 mm radial turret impeller clearance (TS-D04-04); <= 0.40 s spring fail-open time sustaining < 250 ppm CO2 passive stack vent | `TS-D04-04` / `FJ-D04-05` | Pull AC plug with turret running at 80 CFM; verify LOUV1 opens cleanly to 85 deg <= 0.40 s and open walk-in portal stays unobstructed (CTP-03). |
| `LK-D04-02` | `NET-D04-PASS` | `LOUV1 -> LOUV1` | Dual stainless torsion return springs on booth rotary odor drum snapping flush against 6 mm Shore-50A EPDM gasket when GATE_M de-energizes | 2.20 mm nominal EPDM compression (1.45..2.95 mm WC); <= 0.50 s fail-closed odor seal on AC loss | `TS-D04-03` / `FJ-D04-03` | Pull AC plug with rotary drum open 90 deg; verify drum snaps sealed <= 0.50 s and grips feeler uniformly (CTP-03). |
| `LK-D04-03` | `NET-D04-PASS` | `LOUV1 -> LOUV1` | Rev C twin curved under-slat POM-C glide rails (Y=+/-96.65 mm, 193.3 mm clear span) + Ø68 mm passive magnetic-braked drum rollers | <= 3.50 mm nominal / <= 3.95 mm WC inter-slat gap across 43 continuous slats; lifts 48 kg 2g slat bending SF from 0.74x to 3.72x | `TS-D04-01` / `FJ-D04-02` | Verify 4.0 mm paw-pinch no-go blade is rejected across all 43 slats and tie-bars clear belt shrouds at Y=+/-293..307 mm (CTP-02). |
| `LK-D04-04` | `NET-D04-PASS` | `LOUV1 -> LOUV1` | Weighted base plinth under the 120 kg booth, with 4x 100 kg lockable polyurethane swivel transport casters & washable acoustic arch shell | 10.0 mm nominal residential 760 mm doorway margin (W=750 mm, honest Tier B tight pass); 72.0 kg CTP-06 static proof load | `TS-D04-06` / `FJ-D04-01` | CTP-06 static stability proof uses the upgraded 75.0 kg kit ballast cradle (+3.0 kg margin on 72.0 kg target). Caster locking and < 3 deg plinth tilt remain unmeasured on hardware. |

## 4. Pre-Power Multimeter Safety Gates

| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |
|---|---|---|---|---|
| **PPG-D04-01** | AC Mains Isolation & IP54 Plinth Barrier Verification (Unplugged) | True-RMS multimeter (continuity & Megaohm range) | With GFCI cord unplugged, verify clear polycarbonate barrier over TB1 and measure > 10 MOhm between TB1 AC pins and TB2/TB3/TB4 24 V SELV rails. | Open circuit (> 10 MOhm) between 120 V AC mains and all 24 V SELV booth chassis/plinth circuits. |
| **PPG-D04-02** | MCU1 Can Read the Relays but Not Switch Them | Multimeter continuity at TB2, TB3 and the relay terminals | With F4 removed (so the 24 V logic supply cannot bridge closed NC status contacts back to KEST1:13 through PSU1), read each MCU1 signal terminal (TB2:9-13, 21-31) against all of TB3, then against the safety contacts of KEST1 and KSAFE1. Leave out TB2:7-8, 32, which belong to the 24 V supply. Re-seat F4 afterward. | No direct connection (> 1 kOhm) anywhere. The Y32, NC aux and KCMD1/KCMD2 NO EDM status outputs reach MCU1 at TB2:26-31 and go nowhere else. |
| **PPG-D04-03** | Dual-Channel OCC1 and PORT1 Open-on-Trip Check | Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, and for PORT1 at TB3:10-11 and TB3:12-13 | Confirm < 1.0 Ohm at each pair with the deck empty. Then press each corner of the potty dock and the belt down on its own (OCC1, 8 corners), obstruct the portal breakbeam (OCC1 too), and trigger the PORT1 E-stop, one at a time. | Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm). |
| **PPG-D04-04** | Isolated TB4:3/4 40 C Mechanical TFUSE1 Series Proof | Multimeter continuity across TB4:3 (W-D04-17) vs TB4:4 (W-D04-18 -> WASH_V:+24V) | Lift TFUSE1:OUT spade terminal and verify infinite resistance (OL) between TB4:3 and TB4:4/WASH_V:+24V (zero bridge jumper). | Disconnecting TFUSE1 completely isolates WASH_V wall/grate heater and valve supply. |
| **PPG-D04-05** | LOUV1 Spring Fail-Open Mechanical Release & Branch Fuse Audit | Visual inspection + multimeter ohm check across TB2/TB4 + manual LOUV1 swing test | Verify F1=6A, F2=15A, F3=4A, F4=0.5A, F5=1A, F6=5A, F7=10A seated, > 100 Ohm across +24 V/0 V, and rooftop LOUV1 damper springs smoothly to 85 deg open unpowered. | All 7 branch fuses match schedule, zero short-circuit, and LOUV1 opens freely without binding. |
| **PPG-D04-06** | Reset Button, Series KCMD1/KCMD2 & NC Aux Contacts (Power OFF) | Multimeter continuity at TB2 and TB3 | Press RST1 and let it go while reading TB3:14-15. Read the KCMD1 contacts at TB3:7-8 and KCMD2 contacts at TB3:8-9 (verifying each opens independently when its coil is energized on bench), then their coils at TB2:10-11 and TB2:12-13 against TB3. With F4 temporarily removed (so PSU1:+24V and F5 cannot bridge the NC auxiliary or EDM supply terminals to the relay rails driving TB3), read the complementary NC auxiliary contacts of KEST1 (TB2:17 to 28), KSAFE1 (TB2:18 to 29) and the forcibly-guided NO EDM contacts of KCMD1 (TB2:19 to 30), KCMD2 (TB2:20 to 31) unpowered and against TB3 (confirming each EDM NO pair closes < 1.0 Ohm when its coil is energized on bench), then re-seat F4. | RST1 conducts only while pressed. Both KCMD1 and KCMD2 NC contacts are closed (< 1.0 Ohm) in series and isolated from both coils (> 1 MOhm). Each relay NC auxiliary contact conducts (< 1.0 Ohm) while unpowered, each KCMD1/KCMD2 NO EDM contact reads open unpowered (> 1 kOhm landed at TB2, where optocouplers and the buck input return to 0 V; > 1 MOhm with its TB2 wires lifted) and closes (< 1.0 Ohm) when energized, and none has a direct connection to TB3 (> 1 kOhm landed at TB2; > 1 MOhm lifted). |

## 5. Step-by-Step Assembly Sequence (7 Stages)

### Stage 1 (`STG-D04-01`): Weighted Base Plinth, Lockable Casters & Deck Switches

- **DXF Plates:** `d04_base_plinth_side_plate.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D04-01** (`16x` M6x25 A4-70 stainless flange bolts + rivnuts @ **`8.5 N·m`**); **FJ-D04-06** (`16x` M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts @ **`4.5 N·m`**)
- **Tolerance Checks:** **TS-D04-06** (nom `10.000 mm`, WC `[5.500, 14.500] mm`)

1. Inspect both 6 mm 6061-T6 base plinth plates (d04_base_plinth_side_plate.dxf) for the Ø35 mm H7 rotary-drum bore, the 310x84 mm rear drawer bay and four pairs of Ø5.5 mm holes.
2. Bolt plinth plates, sloped washdown basin, and 4x 100 kg lockable transport casters via FJ-D04-01 (16x M6x25 @ 8.5 N*m), confirming overall width <= 750 mm (TS-D04-06, honest Tier B tight pass).
3. Bolt 8 aluminum angles, 30 x 30 x 5 mm and 22 mm long, inside the plinth plates at those holes, ledge on top, with two M5 bolts each (FJ-D04-06 @ 4.5 N*m). Screw a deck switch (OCC1) on each: four for the potty dock and four for the belt.

### Stage 2 (`STG-D04-02`): Belt on Its Own Side Plates: 6202-2RS Ø68 mm Drum Rollers, Glide Rails, Passive Mag Brake & 43 Walking Slats

- **DXF Plates:** `d04_belt_side_plate.dxf`, `d04_tpe_birch_slat_core.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D04-02** (`8x` M6x20 A4-70 stainless SHCS + threadlocker @ **`8.0 N·m`**); **FJ-D04-03** (`8x` M6x25 A4-70 stainless SHCS + nyloc nuts @ **`9.0 N·m`**)
- **Tolerance Checks:** **TS-D04-02** (nom `0.018 mm`, WC `[0.000, 0.036] mm`); **TS-D04-01** (nom `3.500 mm`, WC `[3.050, 3.950] mm`)

1. Slip-fit 6202-2RS sealed bearings into the unilateral H7 Ø35 mm bores of both belt side plates (d04_belt_side_plate.dxf, 792.0 mm apart; 0.000..+0.036 mm WC fit, TS-D04-02) and secure retainers via FJ-D04-03 @ 9.0 N*m.
2. Join the two plates with the transverse tie-bars (X=-125, +545, Z=184 mm). Fit the front riser pedestals, twin curved POM-C glide rails (Y=+/-96.65 mm, 193.3 mm span), 8 mm POM-C side tracks and both roller hoods. The front hood's cover slopes down over the trench at the doorway. The tie-bars, pedestals and rails use FJ-D04-02 @ 8.0 N*m.
3. Mount front/rear Ø68 mm passive aluminum drum rollers with quiet bearing blocks and passive magnetic drag brake caliper (0 W belt drive).
4. Assemble all 43 marine-sealed birch core slats (d04_tpe_birch_slat_core.dxf + TPE tread) into the endless belt loop on 42.0 mm pitch and verify <= 3.50 mm nominal / <= 3.95 mm WC anti-claw gap (TS-D04-01; LK-D04-03).
5. Lower the belt onto its four deck switches. Mark where their plungers touch, and drill a dimple 1.5 mm deep at each mark to stop it sliding. Press each corner down by 1 mm: nothing but the switches may touch the belt.

### Stage 3 (`STG-D04-03`): Rear Self-Rinsing Grate, Rotary Odor Drum, Wall/Grate Wash Bar & 80 mm Drawer

- **DXF Plates:** `d04_dock_tray.dxf`, `d04_booth_relief_grate.dxf`
- **Tolerance Checks:** **TS-D04-03** (nom `2.200 mm`, WC `[1.450, 2.950] mm`); **TS-D04-05** (nom `4.000 mm`, WC `[2.900, 5.100] mm`)

1. Mount GATE_M 24 V rotary odor drum and dual torsion return springs at X=-430, Z=152 mm, adjusting the 6 mm EPDM perimeter seal to 2.20 mm compression (TS-D04-03; LK-D04-02).
2. Seat the 80 mm sealed waste cassette + graywater tank drawer inside the 84 mm plinth bay (Z=34..114 inside Z=32..116, 4.0 mm nominal clearance, TS-D04-05).
3. Mount the wall/grate wash & warm-breeze bar with thermally bonded 40 C mechanical TFUSE1.
4. Weld the 304 SS stiffeners under the tray (d04_dock_tray.dxf): 3 mm strips 19 mm deep along both sides and the rear, a 14 x 9 mm bar between its window and the spray slot, and 7 strips, 2 mm thick and 21 mm deep, across the window from front to back, 65 mm apart and level with the tray's top. The 7 strips hold up the grate's bars. The front 17 mm of each is only 10 mm deep, to clear the wash bar.
5. Lay the 6-slot 304 SS relief grate (d04_booth_relief_grate.dxf) on four dowels in the tray. Together they are the potty dock.
6. Lower the potty dock onto its four deck switches. Mark where their plungers touch, and drill a dimple 1.5 mm deep at each mark to stop it sliding. Press each corner down by 1 mm: nothing but the switches may touch the potty dock.

### Stage 4 (`STG-D04-04`): Semi-Enclosed Acoustic Arch Shell, Washable Foam Tiles & 760 mm Splash Liners

- **DXF Plates:** `d04_acoustic_arch_side_frame.dxf`, `d04_interior_splash_liner.dxf`
- **Desktop-FDM STLs:** `d04_open_portal_breakbeam_hood.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D04-04** (`24x` M6x25 A4-70 flange bolts + closed-cell EPDM acoustic isolation washers @ **`6.5 N·m`**)

1. Bolt both 5052-H32 acoustic arch side frames (d04_acoustic_arch_side_frame.dxf) and roof arch onto the plinth via FJ-D04-04 (24x M6x25 + EPDM isolation washers @ 6.5 N*m), confirming 940 mm clear headroom and permanently open front walk-in portal.
2. Adhere all 8 washable sealed-skin closed-cell acoustic foam tiles inside the upper shell and bolt panoramic side panes + both 440x760 mm interior splash liners (d04_interior_splash_liner.dxf).
3. Mount twin d04_open_portal_breakbeam_hood housings onto the +X walk-in portal frame to shield OCC1 optical sensors from spray and ambient light.

### Stage 5 (`STG-D04-05`): Rooftop Dual-Stage HEPA H13 + 2.5 kg Carbon Turret, Ø204 mm Impeller & Fail-Open LOUV1

- **DXF Plates:** `d04_rooftop_turret_baffle.dxf`
- **Desktop-FDM STLs:** `d04_80cfm_turret_impeller_204mm.stl`, `d04_louver_fail_open_hinge_bracket.stl`, `d04_hepa_carbon_filter_latch.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D04-05** (`12x` M5x16 ISO 4762 A4-70 socket cap screws + nyloc nuts @ **`4.8 N·m`**)
- **Tolerance Checks:** **TS-D04-04** (nom `10.000 mm`, WC `[9.100, 10.900] mm`)

1. Bolt d04_rooftop_turret_baffle.dxf (Ø224 mm central port) and the turret enclosure onto the booth roof via FJ-D04-05 (12x M5x16 @ 4.8 N*m) with closed-cell acoustic gasket.
2. Mount the balanced PETG-CF d04_80cfm_turret_impeller_204mm on the 24 V brushless blower shaft verifying 10.00 mm radial tip clearance (9.10..10.90 mm WC, TS-D04-04).
3. Install H13 HEPA pre-stage + 2.5 kg carbon cassette secured by 4x d04_hepa_carbon_filter_latch clamps, and fit twin d04_louver_fail_open_hinge_bracket clevises with torsion springs proving LOUV1 snaps 10->85 deg open <= 0.40 s unpowered (LK-D04-01; honest Tier B 1.15 kg overhead mass).

### Stage 6 (`STG-D04-06`): IP54 Plinth DIN Rail Enclosure (TB1-TB4), 288 W SELV PSU & 54-Wire Harness

1. Mount rear IP54 plinth enclosure above the splash drain line with TB1 (barriered AC), TB2 (24 V SELV/LPS), TB3 (red STO), TB4 (sky-blue DOM-ACT), IEC Class II 24 V 12 A (288 W) PSU, KEST1, KSAFE1, KCMD1 and KCMD2. Mount RST1 where the whole deck is in view, with LED1 beside it.
2. Wire the eight deck switches in series with the light beam's two outputs: one contact of each switch and one output between TB3:1 and TB3:2, the others between TB3:4 and TB3:5.
3. Shim the deck switches until nothing rocks. With the deck clean and dry, stand 0.4 kg on each corner of the potty dock and 0.6 kg on each corner of the belt, one corner at a time. Turn that corner's spring until its switch just opens, after 1 mm of travel at most. It must close again when the weight comes off.
4. Terminate all 54 UL 1015/2464 wires (W-D04-01..W-D04-54) with ferrules and perform 20 N tug tests, keeping every TB3 safety loop isolated from MCU1 (TB2:7-13 and 21-32) and TFUSE1 isolated across TB4:3/4.
5. Verify zero jumper bridge between TB4:3 (pre-TFUSE1) and TB4:4 (post-TFUSE1 -> WASH_V).

### Stage 7 (`STG-D04-07`): Pre-Power Multimeter Gates (PPG-D04-01..06) & Unmanned CTP-01..CTP-06

1. With AC cord unplugged, pass all 6 Pre-Power Safety Gates (PPG-D04-01 through PPG-D04-06) including manual LOUV1 spring fail-open release check.
2. Energize via GFCI outlet only after qualified owner review; confirm 24.0 V on TB2:1, 0.0 V on TB4 until RST1 is pressed and let go, 0.0 V on TB4 whenever 5.0 kg ballast sits on deck OR portal breakbeam/PORT1 E-stop trips, and LOUV1 snaps to 85 deg open on AC plug pull.
3. Before every test, press each corner of the deck down on its own: KSAFE1 has to drop each time. Nothing else finds a deck switch that sticks closed.
4. Review docs/D04_SHOP_CHECKLIST.md and record unmanned CTP-01..CTP-06 measurements using the upgraded 75.0 kg kit ballast cradle (+3.0 kg margin on the 72.0 kg D04 target; hardware_status=unmeasured).

## 6. What the MCU1 Software Must Do

[The reference code](../src/dog_machines/wash_controller.py) covers all of this but the heater and the light, and [a check](../src/dog_machines/wash_sweep.py) tries every order of events on it, including open and shorted status wires. It has never run on a controller. The times are guesses until a bench test sets them. The relays have to keep a dog safe without it.

- **Power-up.** Run nothing until `KEST1` and `KSAFE1` have read open at the same time. One that never does has a wire jammed on. After a restart in mid-use, that means pressing the E-stop and `RST1`.
- **Paired status wires.** Read both the `Y32` output and the NC auxiliary contact of `KEST1` and `KSAFE1`. If a pair reads the same (both high or both low), switch every output off immediately; if the mismatch lasts `50 ms` past contact stagger, latch a wire fault, forget any pending wash, light `LED1`, and run nothing until power is cycled.
- **Command-relay EDM.** Read the forcibly-guided NO contact (`33-34`) of `KCMD1` and `KCMD2` against whether any load command is on. While idle, refuse to start a load if either NO contact reads high; while commanding a load, both must close within `50 ms`. Any EDM mismatch lasting `50 ms` (such as a dormant welded NC contact, broken coil/diode-OR, or stuck-ON driver) latches a fault, lights `LED1`, and holds every load off until power is cycled.
- **Visit.** Count one when `KSAFE1` has read open for `5 s` while `KEST1` reads closed. A reset opens `KSAFE1` for only about 1 s.
- **Wash.** After a visit, wait until `KSAFE1` has read closed for `10 s`. Then run one wash: `GATE_M` for `5 s`, then `WASH_V` for `20 s`. Never run the two steps together.
- **Interruption.** If `KSAFE1` opens during a wash, switch every command off. Run the whole wash again after the next wait.
- **No surprise washes.** Forget the visit if `KEST1` opens or the power fails.
- **Heater.** Switch it off at `36 °C`, and whenever `TEMP1` reads open or shorted.
- **Fault light.** Light `LED1` whenever a paired status-wire or EDM fault is latched; the controller runs nothing until power is cycled.

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.build_manual --check
```
