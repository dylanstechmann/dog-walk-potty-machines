# D02 Step-by-Step Build & Wiring Harness Manual (`rev_c` / Rev C)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/d02/build-manual.json`](../machines/d02/build-manual.json) pending owner review.

> **Safety Warning:** QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All deck/sump circuits operate strictly at <= 24 V DC SELV.

- **Power Architecture:** `120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 12 A (288 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel Hardware STO (KSAFE1) + Walk-Mode Belt Relay (KWALK1 + WKEY1) + 40 C Mechanical TFUSE1`
- **Electrical Wires:** **`84`** · **Mechanical Linkages:** **`1`** · **Assembly Stages:** **`8`**
- **Printable Qualification Runbook:** [`D02_SHOP_CHECKLIST.md`](D02_SHOP_CHECKLIST.md)

![D02 Harness & Linkage Diagram](manuals/d02_harness_diagram.svg)

## Electrical Parts to Buy

Each part is listed once. Check the relays, the main fuse and the thermal cutoff against [the buying notes](SAFETY_SCHEMATICS_AND_SUB_BOMS.md#4-buying-the-electrical-parts) before ordering. NO means normally open, and NC normally closed.

| Part | What to Buy | Rating | Qty |
|---|---|---|---:|
| `AC_GFCI` | 120 V AC power cord with a GFCI plug | at least 5 A at 120 V AC | 1 |
| `PSU1` | IEC Class II power supply with a 24 V DC SELV output | at least 12 A at 24 V DC | 1 |
| `F1-F10` | DIN-rail fuse holders with fuses. F1 is on 120 V AC, the rest on 24 V DC | F1 5 A, F2 15 A, F3 3 A, F4 0.5 A, F5 1 A, F6 10 A, F7 5 A, F8 10 A, F9 1 A, F10 2 A | 10 |
| `TB1-TB4` | DIN-rail terminals, plus a 0 V bridge bar for TB4 | TB1 2, TB2 47, TB3 24, TB4 9 | 82 |
| `KEST1` | Dual-channel force-guided E-stop relay with a monitored manual start | 3 NO + 1 NC contacts; at least 15 A on 13-14 at 24 V DC; status output for 0.01 A, on while the contacts are closed | 1 |
| `RST1` | Reset button that springs back when released | 1 NO contact | 1 |
| `KSAFE1` | Dual-channel force-guided safety relay with a start loop and a start delay | 4 NO + 1 NC contacts; at least 7.5 A on 13-14, 3.2 A on 23-24, 8.2 A on 33-34, 1.6 A on 43-44 at 24 V DC; status output for 0.01 A, on while the contacts are closed; start delay at least 1000 ms | 1 |
| `KWALK1` | Dual-channel force-guided belt relay with a start loop | 2 NO + 1 NC contacts; at least 7.5 A on 13-14, 1.6 A on 23-24 at 24 V DC; status output for 0.01 A, on while the contacts are closed | 1 |
| `WKEY1` | Walk key on a cord, and the socket it plugs into | 2 NO + 2 NC contacts | 1 |
| `DIAL1` | Walk speed dial, a 10 kΩ linear potentiometer with a 1.2 kΩ resistor at each end | — | 1 |
| `OCC1` | Sprung deck switches, each on an aluminum angle, with a pointed plunger, two NC contacts and an adjustable spring: four under the belt | 2 NC contacts; opens within 1 mm of travel at 0.9 kg (belt) more than the deck's own weight | 4 |
| `PAW1` | Set: one latching E-stop button and two apron switches, front and rear, each dual-NC | 2 NC contacts | 1 |
| `TFUSE1` | Bimetallic thermal cutoff that stays open after a trip | at least 8.2 A at 24 V DC; opens by 40 °C | 1 |
| `TEMP1` | 10 kΩ NTC thermistor on the rinse heater, accurate to 0.5 °C at 36 °C | — | 1 |
| `MCU1` | Controller board with an isolated 24 V to 5 V converter, and an optocoupler for every signal to or from the 24 V side | draws at most 0.25 A at 24 V DC | 1 |
| `KCMD1-KCMD2` | IEC 61810-3 Class A force-guided relays that sense every command, block restarts in series, and report NO EDM contacts to MCU1 | 1 NO + 2 NC contacts | 2 |
| `BELT_M` | Soft-start, torque-limited brushless belt gearmotor with an enable input, a PWM speed input and an output that releases the brake while it runs | at least 1.6 A on BRK_OUT at 24 V DC; draws at most 6 A at 24 V DC | 1 |
| `SPR_BRK` | Spring-applied 8 N·m belt brake that needs power to release, with a varistor across its coil | draws at most 1.25 A at 24 V DC; grips within 31 ms of losing power | 1 |
| `LED1` | LED panel light for a stopped blower, clogged filter, status-wire or EDM fault | draws at most 0.02 A at 5 V DC | 1 |
| `SCRP_M` | Scraper gearmotor with an enable input | draws at most 2.5 A at 24 V DC | 1 |
| `WASH_V` | Normally closed rinse valve and its heater, switched by an enable input | draws at most 6.5 A at 24 V DC | 1 |
| `FAN1` | 55 CFM brushless blower with an open-collector speed output | draws at most 1.2 A at 24 V DC | 1 |
| `DP1` | Adjustable pressure switch across the carbon filter, with a contact that opens as the filter clogs | 1 NC contact | 1 |

- **Already in the weight estimate:** `PSU1`, `KSAFE1`, `FAN1` in `safety_sto_psu_and_blower_drive`; `TFUSE1` in `underdeck_warm_rinse_airknife_bar`; `BELT_M`, `SPR_BRK` in `soft_start_belt_rollers_and_drive`. The other parts here are not counted.
- **Not in this table:** the enclosure, DIN rail, wire, ferrules and connectors. Section 2 gives each wire's gauge and color, but no lengths.

## 1. DIN Rail Terminal Block Map (`TB1`–`TB4`)

| Block | Domain | Voltage Rating | Color Code | Terminals |
|---|---|---|---|---|
| **TB1** | `DOM-SUPPLY` | 120 V AC GFCI-protected upstream only -> F1 5 A DIN fuse holder -> IEC Class II PSU | Gray / Barriered AC Cover | `TB1:1` (AC-L (via F1 5 A DIN fuse holder)), `TB1:2` (AC-N (return to GFCI cord)) |
| **TB2** | `DOM-SUPPLY` | 24 V DC SELV (UL 62368-1 ES1, 12 A max) + isolated < 100 VA UL Class 2 / LPS 5 V buck feed | Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS) | `TB2:1` (+24 V Main Power Bus (via F2 15 A DIN fuse)), `TB2:2` (0 V SELV Star-Point Bus (14 AWG trunk from TB4:0V bar)), `TB2:3` (+24 V Continuous Odor Fan (via F3 3 A DIN fuse)), `TB2:4` (0 V Odor Fan Return), `TB2:5` (+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)), `TB2:6` (0 V KSAFE1 Relay Coil Return A2), `TB2:7` (+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)), `TB2:8` (0 V Isolated 5 V LPS Buck Return), `TB2:9` (Isolated Optocoupled MCU1 -> BELT_M EN Signal Pair (non-safety)), `TB2:10` (KCMD1 Coil Supply, On While Any MCU1 Command Is On), `TB2:11` (KCMD1 Coil Return), `TB2:12` (KCMD2 Coil Supply, On While Any MCU1 Command Is On), `TB2:13` (KCMD2 Coil Return), `TB2:14` (+24 V Main Feed After KEST1), `TB2:15` (+24 V KEST1 Supply A1 (via F5 1 A DIN fuse)), `TB2:16` (0 V KEST1 Supply Return A2), `TB2:17` (+24 V KWALK1 Belt and Brake Feed After KEST1), `TB2:18` (+24 V KWALK1 Supply A1 After KEST1 (via F9 1 A DIN fuse)), `TB2:19` (0 V KWALK1 Supply Return A2), `TB2:20` (+24 V for KEST1 NC Aux 41 (via F4 0.5 A)), `TB2:21` (+24 V for KSAFE1 NC Aux 51 (via F4 0.5 A)), `TB2:22` (+24 V for KWALK1 NC Aux 41 (via F4 0.5 A)), `TB2:23` (+24 V for KCMD1 Forcibly-Guided NO EDM 33 (via F4 0.5 A)), `TB2:24` (+24 V for KCMD2 Forcibly-Guided NO EDM 33 (via F4 0.5 A)), `TB2:25` (Isolated Optocoupled MCU1 -> SCRP_M EN Signal Pair (non-safety)), `TB2:26` (Isolated Optocoupled MCU1 -> WASH_V EN Signal Pair (non-safety)), `TB2:27` (Rinse Heater Temperature), `TB2:28` (Rinse Heater Temperature 0 V), `TB2:29` (+24 V for the Fan Speed Optocoupler (via F4 0.5 A)), `TB2:30` (Fan Speed Pulses), `TB2:31` (Filter Pressure Switch 0 V), `TB2:32` (Filter Pressure Switch), `TB2:33` (Isolated Optocoupled MCU1 -> BELT_M Speed Signal Pair (non-safety)), `TB2:34` (Walk Speed Dial 5 V), `TB2:35` (Walk Speed Dial Wiper), `TB2:36` (Walk Speed Dial 0 V), `TB2:37` (Fault Light +5 V), `TB2:38` (Fault Light 0 V), `TB2:39` (KEST1 Status), `TB2:40` (KSAFE1 Status), `TB2:41` (KWALK1 Status), `TB2:42` (KEST1 Complementary NC Status), `TB2:43` (KSAFE1 Complementary NC Status), `TB2:44` (KWALK1 Complementary NC Status), `TB2:45` (KCMD1 Forcibly-Guided NO EDM Readback), `TB2:46` (KCMD2 Forcibly-Guided NO EDM Readback), `TB2:47` (0 V Return of the Status Optocouplers) |
| **TB3** | `DOM-STO` | 24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1) | Crimson / Safety Red | `TB3:1` (STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)), `TB3:2` (STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)), `TB3:3` (STO Ch1 Monitor Return (WKEY1:CH1_NC_OUT -> KSAFE1:S12)), `TB3:4` (STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)), `TB3:5` (STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)), `TB3:6` (STO Ch2 Monitor Return (WKEY1:CH2_NC_OUT -> KSAFE1:S22)), `TB3:7` (KSAFE1 Start Loop Out (KSAFE1:Y1 -> KCMD1:11 NC)), `TB3:8` (KSAFE1 Start Loop Mid-Series (KCMD1:12 -> KCMD2:11 NC)), `TB3:9` (KSAFE1 Start Loop Return (KCMD2:12 -> KSAFE1:Y2)), `TB3:10` (E-Stop Ch1 Out (KEST1:S11 -> PAW1:CH1_NC_IN)), `TB3:11` (E-Stop Ch1 Return (PAW1:CH1_NC_OUT -> KEST1:S12)), `TB3:12` (E-Stop Ch2 Out (KEST1:S21 -> PAW1:CH2_NC_IN)), `TB3:13` (E-Stop Ch2 Return (PAW1:CH2_NC_OUT -> KEST1:S22)), `TB3:14` (Reset Loop Out (KEST1:S33 -> RST1:NO_IN)), `TB3:15` (Reset Loop Return (RST1:NO_OUT -> KEST1:S34)), `TB3:16` (STO Ch1 Walk Key Link (KEST1:24 -> WKEY1:CH1_NC_IN)), `TB3:17` (STO Ch2 Walk Key Link (KEST1:34 -> WKEY1:CH2_NC_IN)), `TB3:18` (Walk Key Ch1 Out (KWALK1:S11 -> WKEY1:CH1_NO_IN)), `TB3:19` (Walk Key Ch1 Return (WKEY1:CH1_NO_OUT -> KWALK1:S12)), `TB3:20` (Walk Key Ch2 Out (KWALK1:S21 -> WKEY1:CH2_NO_IN)), `TB3:21` (Walk Key Ch2 Return (WKEY1:CH2_NO_OUT -> KWALK1:S22)), `TB3:22` (KWALK1 Start Loop Out (KWALK1:Y1 -> KCMD1:21 NC)), `TB3:23` (KWALK1 Start Loop Mid-Series (KCMD1:22 -> KCMD2:21 NC)), `TB3:24` (KWALK1 Start Loop Return (KCMD2:22 -> KWALK1:Y2)) |
| **TB4** | `DOM-ACT` | 24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1 or PAW1 opens, or while WKEY1 is in). TB4:1 and TB4:8 are also live while KWALK1 is closed | Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged) | `TB4:1` (Switched Belt +24 V (via F6 10 A DIN fuse)), `TB4:2` (Belt 0 V Return (bridged to TB4 0 V comb bar)), `TB4:3` (Switched Scraper +24 V (via F7 5 A DIN fuse)), `TB4:4` (Scraper 0 V Return (bridged to TB4 0 V comb bar)), `TB4:5` (Switched Wash Feed Upstream of TFUSE1 ONLY (via F8 10 A DIN fuse)), `TB4:6` (Thermal-Gated Wash Supply Strictly Downstream of TFUSE1:OUT), `TB4:7` (Wash Heater/Solenoid 0 V Return (bridged to TB4 0 V comb bar)), `TB4:8` (Switched Brake Release +24 V (via F10 2 A DIN fuse)), `TB4:9` (Brake 0 V Side, Switched by BELT_M) |

## 2. Point-to-Point Wiring Harness Schedule (`W-D02-01`–`W-D02-84`)

Every wire enforces **`ampacity >= 1.25×` circuit max current** AND **`ampacity >=` upstream branch fuse**, no `MCU1` wire on `TB3` or on a safety relay other than its status output, and `WASH_V` strictly downstream of `TFUSE1`.

| Wire ID | Net ID | From | Via | To | AWG (Ampacity) | Max I / Fuse | Color & Termination | Routing Note |
|---|---|---|---|---|---|---:|---|---|
| `W-D02-01` | `NET-D02-PWR` | `AC_GFCI:L` | `TB1:1` | `PSU1:AC-L` | `16 AWG` (`16.0 A`) | `2.50 A` / `F1 5.0 A` | Black (UL 1015 105 C 600 V) · 1.5 mm^2 insulated bootlace ferrule | Keep strictly inside IP54 barriered mains compartment; >= 8 mm creepage from SELV. |
| `W-D02-02` | `NET-D02-PWR` | `AC_GFCI:N` | `TB1:2` | `PSU1:AC-N` | `16 AWG` (`16.0 A`) | `2.50 A` / `F1 5.0 A` | White (UL 1015 105 C 600 V) · 1.5 mm^2 insulated bootlace ferrule | Route paired with W-D02-01 inside strain-relieved mains gland. |
| `W-D02-03` | `NET-D02-PWR` | `PSU1:+24V` | `TB2:1` | `KEST1:13` | `14 AWG` (`20.0 A`) | `12.00 A` / `F2 15.0 A` | Brown/Red (SELV +24V) · 2.5 mm^2 insulated bootlace ferrule + DIN bridge bar | Main SELV feeder into KEST1, which carries every actuator. Sized >= 1.25x the 12 A PSU rating and >= the 15 A F2 fuse. KEST1:13/14 needs two series contacts rated >= 15 A at 24 V DC. |
| `W-D02-04` | `NET-D02-PWR` | `TB4:0V_COMB_BAR` | `TB2:2` | `PSU1:0V` | `14 AWG` (`20.0 A`) | `12.00 A` / `F2 15.0 A` | Blue (SELV 0V Star Trunk) · 2.5 mm^2 insulated bootlace ferrule + DIN bridge bar | Dedicated 14 AWG 12 A star-point 0 V trunk linking bridged TB4:2/4/7 actuator returns back to PSU1:0V. |
| `W-D02-05` | `NET-D02-PWR` | `PSU1:+24V_BUS` | `TB2:5` | `KSAFE1:A1` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Red/Orange (KSAFE1 Coil +24V) · 0.5 mm^2 insulated ferrule | Dedicated 1 A F5-fused supply feeding force-guided safety relay coil A1 (independent of MCU1). |
| `W-D02-06` | `NET-D02-PWR` | `KSAFE1:A2` | `TB2:6` | `PSU1:0V_BUS` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Blue/Red (KSAFE1 Coil 0V) · 0.5 mm^2 insulated ferrule | Dedicated KSAFE1 coil A2 return to TB2 0 V star bus (separated from 12 A actuator return trunk). |
| `W-D02-07` | `NET-D02-FAN` | `PSU1:+24V_BUS` | `TB2:3` | `FAN1:+24V` | `18 AWG` (`12.0 A`) | `1.20 A` / `F3 3.0 A` | Orange (Continuous Odor) · 1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2 | Unswitched continuous 28 W odor rail; remains active when KSAFE1 opens on occupancy. |
| `W-D02-08` | `NET-D02-FAN` | `FAN1:0V` | `TB2:4` | `PSU1:0V_BUS` | `18 AWG` (`12.0 A`) | `1.20 A` / `F3 3.0 A` | Blue/White · 1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2 | Route along rear dry cable duct clear of washdown spray zone. |
| `W-D02-09` | `NET-D02-OCC` | `KSAFE1:S11` | `TB3:1` | `OCC1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Yellow (STO Ch1 Pulse) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | KSAFE1 Ch1 test-pulse output feeding safety channel 1 of the OCC1 deck switches. |
| `W-D02-10` | `NET-D02-OCC` | `OCC1:CH1_NC_OUT` | `TB3:2` | `KEST1:23` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Yellow (STO Ch1 Series) · 0.5 mm^2 insulated ferrule | Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open. |
| `W-D02-11` | `NET-D02-WKEY1` | `WKEY1:CH1_NC_OUT` | `TB3:3` | `KSAFE1:S12` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Black (STO Ch1 Return) · 0.5 mm^2 insulated ferrule | Ch1 return to KSAFE1:S12 through a WKEY1 NC contact, which opens while the walk key is in. |
| `W-D02-12` | `NET-D02-OCC` | `KSAFE1:S21` | `TB3:4` | `OCC1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Violet (STO Ch2 Pulse) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Cross-fault monitored Ch2 test-pulse output routed in separate sleeve from Ch1. |
| `W-D02-13` | `NET-D02-OCC` | `OCC1:CH2_NC_OUT` | `TB3:5` | `KEST1:33` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Violet (STO Ch2 Series) · 0.5 mm^2 insulated ferrule | Series Ch2 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open. |
| `W-D02-14` | `NET-D02-WKEY1` | `WKEY1:CH2_NC_OUT` | `TB3:6` | `KSAFE1:S22` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/White (STO Ch2 Return) · 0.5 mm^2 insulated ferrule | Ch2 return to KSAFE1:S22 through a WKEY1 NC contact, which opens while the walk key is in. |
| `W-D02-15` | `NET-D02-ACT1` | `KSAFE1:14` | `TB4:1` | `BELT_M:+24V` | `16 AWG` (`16.0 A`) | `6.00 A` / `F6 10.0 A` | Sky Blue (Switched Belt) · 1.5 mm^2 insulated ferrule + IP67 XT60/Deutsch | STO-gated belt motor supply; dead when KSAFE1 drops. SPR_BRK has its own feed at TB4:8, because charge in the motor can keep this one up. |
| `W-D02-16` | `NET-D02-ACT1` | `BELT_M:0V` | `TB4:2` | `TB4:0V_COMB_BAR` | `16 AWG` (`16.0 A`) | `7.25 A` / `F6 10.0 A` | Dark Blue (Actuator 0V) · 1.5 mm^2 insulated ferrule | Twisted with W-D02-15 to minimize brushless EMI; bridged to TB2:2 via W-D02-04. Also carries the 1.25 A that BELT_M:BRK_OUT returns from SPR_BRK. |
| `W-D02-17` | `NET-D02-ACT2` | `KSAFE1:24` | `TB4:3` | `SCRP_M:+24V` | `18 AWG` (`12.0 A`) | `2.50 A` / `F7 5.0 A` | Cyan (Switched Scraper) · 1.0 mm^2 insulated ferrule + IP67 2-pin | STO-gated under-deck solid-waste scraper supply; 0 V whenever deck occupied. |
| `W-D02-18` | `NET-D02-ACT2` | `SCRP_M:0V` | `TB4:4` | `TB4:0V_COMB_BAR` | `18 AWG` (`12.0 A`) | `2.50 A` / `F7 5.0 A` | Dark Blue (Actuator 0V) · 1.0 mm^2 insulated ferrule | Drip-loop before entering dry side wiring channel; bridged to TB2:2 via W-D02-04. |
| `W-D02-19` | `NET-D02-THERM` | `KSAFE1:34` | `TB4:5` | `TFUSE1:IN` | `16 AWG` (`16.0 A`) | `6.50 A` / `F8 10.0 A` | Crimson (Heater Feed Upstream) · 1.5 mm^2 high-temp PTFE ferrule + ceramic crimp | Terminates strictly on TB4:5 (isolated from TB4:6) feeding series 40 C bimetallic cutoff TFUSE1:IN. |
| `W-D02-20` | `NET-D02-ACT3` | `TFUSE1:OUT` | `TB4:6` | `WASH_V:+24V_HEATER_SOL` | `16 AWG` (`16.0 A`) | `6.50 A` / `F8 10.0 A` | Crimson/White (Thermal-Gated) · 1.5 mm^2 high-temp PTFE ferrule + IP67 2-pin | Dedicated downstream terminal TB4:6 (zero jumper to TB4:5); TFUSE1 open cuts 140 W heater <= 40 C. |
| `W-D02-21` | `NET-D02-ACT3` | `WASH_V:0V` | `TB4:7` | `TB4:0V_COMB_BAR` | `16 AWG` (`16.0 A`) | `6.50 A` / `F8 10.0 A` | Dark Blue (Actuator 0V) · 1.5 mm^2 high-temp PTFE ferrule | Route inside silicone sleeve above sloped sump pan rim; bridged to TB2:2 via W-D02-04. |
| `W-D02-22` | `NET-D02-CMD` | `PSU1:+24V_LPS` | `TB2:7` | `MCU1:5V_BUCK_IN` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Violet (LPS Logic Feed) · 0.34 mm^2 insulated ferrule | Feeds isolated 24 V -> 5 V UL Class 2 / LPS buck module powering non-safety MCU1 only. |
| `W-D02-23` | `NET-D02-CMD` | `MCU1:5V_BUCK_0V` | `TB2:8` | `PSU1:0V_BUS` | `22 AWG` (`5.0 A`) | `0.25 A` / `F4 0.5 A` | Gray/Blue (LPS 0V) · 0.34 mm^2 insulated ferrule | Dedicated 0 V return for isolated 5 V LPS buck supply. |
| `W-D02-24` | `NET-D02-CMD` | `MCU1:OPTO_TX_PAIR` | `TB2:9` | `BELT_M:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate Gray (Shielded Twisted Pair) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Separate non-safety optocoupled command pair (dedicated TB2:9); zero connection to KSAFE1 or TB3. |
| `W-D02-25` | `NET-D02-SENSE` | `MCU1:CMD_ANY` | `TB2:10` | `KCMD1:A1` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Yellow (Command Sense 1) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Diode-OR 1 of every MCU1 command output, taken after the drivers |
| `W-D02-26` | `NET-D02-SENSE` | `KCMD1:A2` | `TB2:11` | `MCU1:CMD_0V` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Blue (Command Sense 1 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | The KCMD1 coil stays isolated from its contacts on TB3 |
| `W-D02-27` | `NET-D02-SENSE2` | `MCU1:CMD_ANY2` | `TB2:12` | `KCMD2:A1` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Orange (Command Sense 2) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Independent diode-OR 2 of every MCU1 command output, taken after the drivers |
| `W-D02-28` | `NET-D02-SENSE2` | `KCMD2:A2` | `TB2:13` | `MCU1:CMD_0V2` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/Green (Command Sense 2 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | The KCMD2 coil stays isolated from its contacts on TB3 |
| `W-D02-29` | `NET-D02-INH1` | `KSAFE1:Y1` | `TB3:7` | `KCMD1:11` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Pink (KSAFE1 Start Loop) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | KCMD1 opens this start loop while any command is on |
| `W-D02-30` | `NET-D02-INH1` | `KCMD1:12` | `TB3:8` | `KCMD2:11` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Pink/White (KSAFE1 Start Loop Mid) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Series link from KCMD1 into KCMD2 so a single welded NC contact still blocks restart |
| `W-D02-31` | `NET-D02-INH1B` | `KCMD2:12` | `TB3:9` | `KSAFE1:Y2` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Pink/Gray (KSAFE1 Start Loop Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | KSAFE1 can close only while both KCMD1 and KCMD2 NC contacts are closed |
| `W-D02-32` | `NET-D02-EFEED1` | `KEST1:14` | `TB2:14` | `KSAFE1:13/23/33/43` | `14 AWG` (`20.0 A`) | `12.00 A` / `F2 15.0 A` | Amber/Black (+24 V After KEST1) · 2.5 mm^2 insulated bootlace ferrule + DIN bridge bar | Feeds the KSAFE1 NO commons. Dead whenever KEST1 is open |
| `W-D02-33` | `NET-D02-PWR` | `PSU1:+24V_BUS` | `TB2:15` | `KEST1:A1` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Amber/Red (KEST1 Supply) · 0.5 mm^2 insulated ferrule | Shares F5 with the KSAFE1 coil |
| `W-D02-34` | `NET-D02-PWR` | `KEST1:A2` | `TB2:16` | `PSU1:0V_BUS` | `20 AWG` (`7.5 A`) | `0.20 A` / `F5 1.0 A` | Blue/Black (KEST1 Supply 0 V) · 0.5 mm^2 insulated ferrule | KEST1 supply return |
| `W-D02-35` | `NET-D02-INT2` | `KEST1:S11` | `TB3:10` | `PAW1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Yellow (E-Stop Ch1) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | E-stop Ch1 out to PAW1 |
| `W-D02-36` | `NET-D02-INT2` | `PAW1:CH1_NC_OUT` | `TB3:11` | `KEST1:S12` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Yellow/White (E-Stop Ch1 Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | E-stop Ch1 return, with no MCU1 tap |
| `W-D02-37` | `NET-D02-INT2` | `KEST1:S21` | `TB3:12` | `PAW1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Yellow/Black (E-Stop Ch2) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | E-stop Ch2 out to the second PAW1 contact |
| `W-D02-38` | `NET-D02-INT2` | `PAW1:CH2_NC_OUT` | `TB3:13` | `KEST1:S22` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Yellow/Blue (E-Stop Ch2 Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | E-stop Ch2 return, cross-fault monitored |
| `W-D02-39` | `NET-D02-RST` | `KEST1:S33` | `TB3:14` | `RST1:NO_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Pink/Black (Reset Loop) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Monitored reset. KEST1 closes as RST1 is let go, not as it is pressed |
| `W-D02-40` | `NET-D02-RST` | `RST1:NO_OUT` | `TB3:15` | `KEST1:S34` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Pink/Blue (Reset Loop Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Mount RST1 where the whole deck is in view |
| `W-D02-41` | `NET-D02-EFEED1` | `KEST1:24` | `TB3:16` | `WKEY1:CH1_NC_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Brown (Walk Key NC Ch1) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | WKEY1 opens this loop while the walk key is in, so KSAFE1 cannot run a wash |
| `W-D02-42` | `NET-D02-EFEED1` | `KEST1:34` | `TB3:17` | `WKEY1:CH2_NC_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F5 1.0 A` | Red/Gray (Walk Key NC Ch2) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Second channel of the same walk key interlock |
| `W-D02-43` | `NET-D02-EFEED2` | `KEST1:14` | `TB2:17` | `KWALK1:13/23` | `14 AWG` (`20.0 A`) | `7.25 A` / `F2 15.0 A` | Amber/Blue (+24 V Walk Feed) · 2.5 mm^2 insulated bootlace ferrule + DIN bridge bar | Belt and brake feed for walk mode. Dead whenever KEST1 is open |
| `W-D02-44` | `NET-D02-EFEED2` | `KEST1:14` | `TB2:18` | `KWALK1:A1` | `20 AWG` (`7.5 A`) | `0.20 A` / `F9 1.0 A` | Amber/Yellow (KWALK1 Supply) · 0.5 mm^2 insulated ferrule | KWALK1 loses its supply as KEST1 opens, so the E-stop also stops the belt in walk mode |
| `W-D02-45` | `NET-D02-PWR` | `KWALK1:A2` | `TB2:19` | `PSU1:0V_BUS` | `20 AWG` (`7.5 A`) | `0.20 A` / `F9 1.0 A` | Blue/Yellow (KWALK1 Supply 0 V) · 0.5 mm^2 insulated ferrule | KWALK1 supply return |
| `W-D02-46` | `NET-D02-WKEY2` | `KWALK1:S11` | `TB3:18` | `WKEY1:CH1_NO_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Tan (Walk Key Ch1) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Closed only while the walk key is in |
| `W-D02-47` | `NET-D02-WKEY2` | `WKEY1:CH1_NO_OUT` | `TB3:19` | `KWALK1:S12` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Tan/White (Walk Key Ch1 Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Pulling the key opens this channel and stops the belt |
| `W-D02-48` | `NET-D02-WKEY2` | `KWALK1:S21` | `TB3:20` | `WKEY1:CH2_NO_IN` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Tan/Black (Walk Key Ch2) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Second walk key channel |
| `W-D02-49` | `NET-D02-WKEY2` | `WKEY1:CH2_NO_OUT` | `TB3:21` | `KWALK1:S22` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Tan/Blue (Walk Key Ch2 Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Second walk key channel, cross-fault monitored |
| `W-D02-50` | `NET-D02-WALK` | `KWALK1:14` | `TB4:1` | `BELT_M:+24V` | `16 AWG` (`16.0 A`) | `6.00 A` / `F6 10.0 A` | Sky Blue/White (Walk-Mode Belt) · 1.5 mm^2 insulated ferrule + IP67 XT60/Deutsch | Joins the KSAFE1 belt feed at TB4:1, ahead of F6. Feeds no other actuator |
| `W-D02-51` | `NET-D02-INH2` | `KWALK1:Y1` | `TB3:22` | `KCMD1:21` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Pink/Red (KWALK1 Start Loop) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | KCMD1 opens this start loop while any command is on |
| `W-D02-52` | `NET-D02-INH2` | `KCMD1:22` | `TB3:23` | `KCMD2:21` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Pink/Yellow (KWALK1 Start Loop Mid) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | Series link from KCMD1 into KCMD2 so a single welded NC contact still blocks walk restart |
| `W-D02-53` | `NET-D02-INH2B` | `KCMD2:22` | `TB3:24` | `KWALK1:Y2` | `20 AWG` (`7.5 A`) | `0.10 A` / `F9 1.0 A` | Pink/Green (KWALK1 Start Loop Ret) · 0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12 | KWALK1 can close only while both KCMD1 and KCMD2 NC contacts are closed |
| `W-D02-54` | `NET-D02-KEST` | `PSU1:+24V_LPS` | `TB2:20` | `KEST1:41` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Yellow/Red (KEST1 NC Aux +24 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Feeds the potential-free KEST1:41-42 NC auxiliary contact alone (separate from safety contacts) |
| `W-D02-55` | `NET-D02-KSAFE` | `PSU1:+24V_LPS` | `TB2:21` | `KSAFE1:51` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Pink/Red (KSAFE1 NC Aux +24 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Feeds the potential-free KSAFE1:51-52 NC auxiliary contact alone (separate from safety contacts) |
| `W-D02-56` | `NET-D02-KWALK` | `PSU1:+24V_LPS` | `TB2:22` | `KWALK1:41` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Tan/Red (KWALK1 NC Aux +24 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Feeds the potential-free KWALK1:41-42 NC auxiliary contact alone (separate from safety contacts) |
| `W-D02-57` | `NET-D02-EDM1` | `PSU1:+24V_LPS` | `TB2:23` | `KCMD1:33` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Slate/Red (KCMD1 EDM NO +24 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Feeds the mechanically linked KCMD1:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts) |
| `W-D02-58` | `NET-D02-EDM2` | `PSU1:+24V_LPS` | `TB2:24` | `KCMD2:33` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Slate/White (KCMD2 EDM NO +24 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Feeds the mechanically linked KCMD2:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts) |
| `W-D02-59` | `NET-D02-CMD2` | `MCU1:OPTO_TX2` | `TB2:25` | `SCRP_M:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/Yellow (Opto Non-Safety 2) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Optocoupled non-safety enable to SCRP_M. KCMD1 and KCMD2 sense this command too |
| `W-D02-60` | `NET-D02-CMD3` | `MCU1:OPTO_TX3` | `TB2:26` | `WASH_V:EN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Violet/Blue (Opto Non-Safety 3) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Optocoupled non-safety enable to WASH_V. KCMD1 and KCMD2 sense this command too |
| `W-D02-61` | `NET-D02-BRAKE1` | `KSAFE1:44` | `TB4:8` | `SPR_BRK:+24V` | `20 AWG` (`7.5 A`) | `1.25 A` / `F10 2.0 A` | Sky Blue/Red (Brake Release) · 0.5 mm^2 insulated ferrule + IP67 2-pin | The brake has its own contact, so charge left in BELT_M cannot hold it open. Fit its varistor at the coil |
| `W-D02-62` | `NET-D02-BRAKE2` | `KWALK1:24` | `TB4:8` | `SPR_BRK:+24V` | `20 AWG` (`7.5 A`) | `1.25 A` / `F10 2.0 A` | Sky Blue/Yellow (Walk-Mode Brake Release) · 0.5 mm^2 insulated ferrule + IP67 2-pin | Joins the KSAFE1 brake feed at TB4:8, ahead of F10. Never bridge TB4:8 to TB4:1 |
| `W-D02-63` | `NET-D02-BRAKE3` | `SPR_BRK:0V` | `TB4:9` | `BELT_M:BRK_OUT` | `20 AWG` (`7.5 A`) | `1.25 A` / `F10 2.0 A` | Dark Blue/Red (Brake 0 V Side) · 0.5 mm^2 insulated ferrule + IP67 2-pin | BELT_M closes this only while it runs, so the brake also grips when the belt command goes off |
| `W-D02-64` | `NET-D02-TEMP` | `TEMP1:SIG` | `TB2:27` | `MCU1:TEMP_IN` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Red (Heater Temperature) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | MCU1 must switch the heater off if this reads open or shorted |
| `W-D02-65` | `NET-D02-TEMP` | `TEMP1:0V` | `TB2:28` | `MCU1:TEMP_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Blue (Heater Temperature 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | TEMP1 and TFUSE1 share no wire, so either still works if the other fails |
| `W-D02-66` | `NET-D02-TACH` | `PSU1:+24V_LPS` | `TB2:29` | `MCU1:TACH_24V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Orange (Fan Speed +24 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Powers only the optocoupler input, which keeps the MCU1 0 V apart from the fan's |
| `W-D02-67` | `NET-D02-TACH` | `FAN1:TACH` | `TB2:30` | `MCU1:TACH_IN` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Green (Fan Speed) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Open-collector output. No pulses means the blower has stopped or this wire has come off |
| `W-D02-68` | `NET-D02-CLOG` | `DP1:NC_IN` | `TB2:31` | `MCU1:DP_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Brown (Filter Pressure 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Set the trip pressure on the bench, starting from a clean filter |
| `W-D02-69` | `NET-D02-CLOG` | `DP1:NC_OUT` | `TB2:32` | `MCU1:DP_IN` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Gray (Filter Pressure) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | The contact opens as the filter clogs, so a broken wire reads as a clogged filter too |
| `W-D02-70` | `NET-D02-CMD` | `MCU1:SPEED_TX` | `TB2:33` | `BELT_M:SPEED_IN` | `22 AWG` (`5.0 A`) | `0.05 A` / `F4 0.5 A` | Slate/White (Belt Speed) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | A pulsed signal that sets the speed alone. BELT_M runs only while its steady EN command is on too |
| `W-D02-71` | `NET-D02-DIAL` | `DIAL1:TOP` | `TB2:34` | `MCU1:DIAL_5V` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Brown/Red (Dial 5 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Fit a 1.2 kOhm resistor in series at the dial |
| `W-D02-72` | `NET-D02-DIAL` | `DIAL1:WIPER` | `TB2:35` | `MCU1:DIAL_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Brown/White (Dial Wiper) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Reads about 0.5 to 4.5 V while all three wires are sound. Fit 470 kOhm from this input to 0 V, so a break reads outside that range |
| `W-D02-73` | `NET-D02-DIAL` | `DIAL1:BOTTOM` | `TB2:36` | `MCU1:DIAL_0V` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Brown/Blue (Dial 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Fit a 1.2 kOhm resistor in series at the dial |
| `W-D02-74` | `NET-D02-FAULT` | `MCU1:LED_OUT` | `TB2:37` | `LED1:+5V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Violet (Fault Light) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Drives the light only. Neither KCMD1 nor KCMD2 senses it, so a lit fault light cannot block a restart |
| `W-D02-75` | `NET-D02-FAULT` | `LED1:0V` | `TB2:38` | `MCU1:LED_0V` | `22 AWG` (`5.0 A`) | `0.02 A` / `F4 0.5 A` | White/Black (Fault Light 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Fault light return |
| `W-D02-76` | `NET-D02-KEST` | `KEST1:Y32` | `TB2:39` | `MCU1:KEST_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F5 1.0 A` | Gray/Yellow (KEST1 Status) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | On while KEST1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D02-77` | `NET-D02-KSAFE` | `KSAFE1:Y32` | `TB2:40` | `MCU1:KSAFE_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F5 1.0 A` | Gray/Pink (KSAFE1 Status) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | On while KSAFE1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D02-78` | `NET-D02-KWALK` | `KWALK1:Y32` | `TB2:41` | `MCU1:KWALK_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F9 1.0 A` | Gray/Tan (KWALK1 Status) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | On while KWALK1 is closed. This output is not a safety contact, and a broken wire reads as an open relay |
| `W-D02-79` | `NET-D02-KEST` | `KEST1:42` | `TB2:42` | `MCU1:KEST_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Yellow/Black (KEST1 NC Aux) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | On while KEST1 is open. Must stay opposite KEST1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D02-80` | `NET-D02-KSAFE` | `KSAFE1:52` | `TB2:43` | `MCU1:KSAFE_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Pink/Black (KSAFE1 NC Aux) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | On while KSAFE1 is open. Must stay opposite KSAFE1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D02-81` | `NET-D02-KWALK` | `KWALK1:42` | `TB2:44` | `MCU1:KWALK_NC_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Tan/Black (KWALK1 NC Aux) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | On while KWALK1 is open. Must stay opposite KWALK1:Y32; a broken or +24 V shorted wire disagrees and latches a fault |
| `W-D02-82` | `NET-D02-EDM1` | `KCMD1:34` | `TB2:45` | `MCU1:KCMD1_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Slate (KCMD1 EDM NO) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | High while KCMD1 is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within 50 ms |
| `W-D02-83` | `NET-D02-EDM2` | `KCMD2:34` | `TB2:46` | `MCU1:KCMD2_NO_IN` | `22 AWG` (`5.0 A`) | `0.01 A` / `F4 0.5 A` | Gray/Slate/Black (KCMD2 EDM NO) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | High while KCMD2 is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within 50 ms |
| `W-D02-84` | `NET-D02-KEST` | `MCU1:STAT_0V` | `TB2:47` | `PSU1:0V_BUS` | `22 AWG` (`5.0 A`) | `0.08 A` / `F5 1.0 A` | Gray/Black (Status 0 V) · 0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref) | Joins the 24 V side only. The MCU1 5 V side stays isolated from it |

## 3. Mechanical Linkage & Preload Schedule

| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |
|---|---|---|---|---|---|---|
| `LK-D02-01` | `NET-D02-PASS` | `BELT_M -> SPR_BRK` | 8.0 N*m electromagnetic spring-applied fail-safe brake keyed onto rear Ø20 mm 304 SS drive shaft | 0.30 mm air gap energized; 8.0 N*m holding torque at 0 V (37.1 mm analytical stop from 0.45 m/s) | `TS-D02-02` / `FJ-D02-01` | Verify shaft locks solid by hand at 0 V and halts <= 50.0 mm on CTP-03 mains plug pull. |

## 4. Pre-Power Multimeter Safety Gates

| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |
|---|---|---|---|---|
| **PPG-D02-01** | Mains-to-SELV & Chassis Isolation Check (Power OFF) | Calibrated multimeter (Ohm / continuity mode, AC cord unplugged) | Measure resistance between TB1:1/TB1:2 (AC-L/N) and TB2:1/TB2:2 (+24 V / 0 V SELV) and aluminum chassis. | Open circuit (> 10 MOhm); zero continuity between mains AC and SELV or chassis. |
| **PPG-D02-02** | MCU1 Can Read the Relays but Not Switch Them | Multimeter continuity at TB2, TB3 and the relay terminals | With F4 removed (so the 24 V logic supply cannot bridge closed NC status contacts back to KEST1:13 through PSU1), read each MCU1 signal terminal (TB2:9-13, 25-28, 30-46) against all of TB3, then against the safety contacts of KEST1, KSAFE1 and KWALK1. Leave out TB2:7-8, 29, 47, which belong to the 24 V supply. Re-seat F4 afterward. | No direct connection (> 1 kOhm) anywhere. The Y32, NC aux and KCMD1/KCMD2 NO EDM status outputs reach MCU1 at TB2:39-46 and go nowhere else. |
| **PPG-D02-03** | Dual-Channel OCC1 and PAW1 Open-on-Trip Check | Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, and for PAW1 at TB3:10-11 and TB3:12-13 | Confirm < 1.0 Ohm at each pair with the deck empty. Then press each corner of the belt down on its own (OCC1, 4 corners), and trigger the apron and the E-stop (PAW1), one at a time. | Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm). |
| **PPG-D02-04** | Series 40 C Mechanical TFUSE1 Continuity & Non-Bypass Audit | Multimeter continuity + physical trace of TB4:5 (W-D02-19) vs TB4:6 (W-D02-20) | Unplug TFUSE1 quick-disconnect and check continuity from TB4:5 (KSAFE1:34) to TB4:6 / WASH_V:+24V_HEATER_SOL. | Open circuit (> 1 MOhm) between TB4:5 and TB4:6 when TFUSE1 is lifted; confirms zero bypass of mechanical thermal cutoff. |
| **PPG-D02-05** | Fuse Rating & Polarity Pre-Energization Audit | Visual inspection + multimeter diode/ohm check across TB2/TB4 | Verify F1=5A, F2=15A, F3=3A, F4=0.5A, F5=1A, F6=10A, F7=5A, F8=10A, F9=1A, F10=2A seated and > 100 Ohm between +24V and 0V rails. | All 10 branch fuses match schedule and zero dead-short on +24 V SELV or switched actuator buses. |
| **PPG-D02-06** | Reset Button, Walk Key, Series KCMD1/KCMD2 & NC Aux Contacts (Power OFF) | Multimeter continuity at TB2 and TB3 | Press RST1 and let it go while reading TB3:14-15. Insert and pull WKEY1 while reading its NC pairs (TB3:16 to 3, TB3:17 to 6) and its NO pairs (TB3:18-19, TB3:20-21). Read the KCMD1 contacts at TB3:7-8 and TB3:22-23 and KCMD2 contacts at TB3:8-9 and TB3:23-24 (verifying each opens independently when its coil is energized on bench), then their coils at TB2:10-11 and TB2:12-13 against TB3. With F4 temporarily removed (so PSU1:+24V and F5 cannot bridge the NC auxiliary or EDM supply terminals to the relay rails driving TB3), read the complementary NC auxiliary contacts of KEST1 (TB2:20 to 42), KSAFE1 (TB2:21 to 43), KWALK1 (TB2:22 to 44) and the forcibly-guided NO EDM contacts of KCMD1 (TB2:23 to 45), KCMD2 (TB2:24 to 46) unpowered and against TB3 (confirming each EDM NO pair closes < 1.0 Ohm when its coil is energized on bench), then re-seat F4. Read the belt feed at TB4:1 against the brake feed at TB4:8. Turn DIAL1 from end to end while reading its wiper against its 0 V end (TB2:35-36). | RST1 conducts only while pressed. Both NC pairs open and both NO pairs close with the key in, and the reverse with it out. Both KCMD1 and KCMD2 NC contacts are closed (< 1.0 Ohm) in series and isolated from both coils (> 1 MOhm). Each relay NC auxiliary contact conducts (< 1.0 Ohm) while unpowered, each KCMD1/KCMD2 NO EDM contact reads open unpowered (> 1 kOhm landed at TB2, where optocouplers and the buck input return to 0 V; > 1 MOhm with its TB2 wires lifted) and closes (< 1.0 Ohm) when energized, and none has a direct connection to TB3 (> 1 kOhm landed at TB2; > 1 MOhm lifted). TB4:1 and TB4:8 are not bridged (> 1 kOhm), so BELT_M cannot hold the brake open. The dial reads from about 1.2 to 11.2 kOhm. |

## 5. Step-by-Step Assembly Sequence (8 Stages)

### Stage 1 (`STG-D02-01`): Chassis Skirts, Sloped 304 SS Sump Pan & Deck Switches

- **DXF Plates:** `d02_side_chassis_plate.dxf`, `d02_sump_drip_pan.dxf`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D02-01** (`20x` M6x20 ISO 7380 A4-70 stainless + serrated flanged locknuts @ **`6.5 N·m`**); **FJ-D02-06** (`8x` M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts @ **`4.5 N·m`**)
- **Tolerance Checks:** **TS-D02-06** (nom `31.000 mm`, WC `[25.000, 37.000] mm`)

1. Inspect both 6 mm 6061-T6 side chassis skirts (d02_side_chassis_plate.dxf) for a clean Y=-64 (Z=34..118 mm) drawer cutout and two pairs of Ø5.5 mm holes.
2. Bolt skirts to the 2 mm 304 SS sloped sump pan (d02_sump_drip_pan.dxf, Z=24..34 mm leaving +2.0 mm below drawer) using FJ-D02-01 M6x20 A4 hardware torqued to 6.5 N*m, and verify overall width <= 720 mm (+9 mm hardware) clears a 760 mm doorway (TS-D02-06).
3. Bolt 4 aluminum angles, 30 x 30 x 5 mm and 22 mm long, inside the skirts at those holes, ledge on top, with two M5 bolts each (FJ-D02-06 @ 4.5 N*m). Screw a deck switch (OCC1) on each: four for the belt.

### Stage 2 (`STG-D02-02`): Belt on Its Own Side Plates: 6204-2RS Drum Rollers, Drive, 65 Perforated Slats & Forward Suction Baffle

- **DXF Plates:** `d02_belt_side_plate.dxf`, `d02_perforated_slat_profile.dxf`
- **Desktop-FDM STLs:** `d02_underbelt_glide_rail_clip.stl`
- **Tolerance Checks:** **TS-D02-02** (nom `0.018 mm`, WC `[0.000, 0.036] mm`); **TS-D02-01** (nom `3.000 mm`, WC `[2.550, 3.450] mm`)

1. Slip-fit 4x waterproof 6204-2RS bearings into the unilateral H7 Ø47 mm bores of both belt side plates (d02_belt_side_plate.dxf, 1118.0 mm apart; 0.000..+0.036 mm fit, TS-D02-02) and seat external stainless circlips.
2. Join the two plates with the crossbars (X=-420, +550). Mount the 6x d02_underbelt_glide_rail_clip saddles along twin longitudinal rails (Y=+/-93.35 mm, 186.7 mm clear span), then the 10 mm POM-C side tracks and both roller hoods.
3. Hang the 4 mm stainless under-deck forward suction baffle from the crossbars (X=-120..+555 mm, Z=222..226 mm) so 55 CFM negative pressure focuses strictly on the 8 rear relief slats.
4. Fit Ø20 mm 304 SS shafts, 8.0 N*m fail-safe spring brake (LK-D02-01), 24 V belt drive, and 65 POM-C drainage slats, which close the loop with 7.8 mm of slack; verify every inter-slat gap <= 3.0 mm nominal (<= 3.45 mm WC, TS-D02-01).
5. Lower the belt onto its four deck switches. Mark where their plungers touch, and drill a dimple 1.5 mm deep at each mark to stop it sliding. Press each corner down by 1 mm: nothing but the switches may touch the belt.

### Stage 3 (`STG-D02-03`): Under-Deck Scraper Bar, Wash/Air-Knife Manifold & 80 mm Waste Drawer

- **DXF Plates:** `d02_scraper_blade_bar.dxf`
- **Desktop-FDM STLs:** `d02_wash_nozzle_manifold_block.stl`
- **Fastener Torques (synced to `bench-prototype-pack.json`):** **FJ-D02-04** (`8x` M5x14 ISO 7380 A4-70 stainless + nyloc nuts @ **`3.5 N·m`**)
- **Tolerance Checks:** **TS-D02-03** (nom `1.200 mm`, WC `[0.550, 1.850] mm`); **TS-D02-04** (nom `2.000 mm`, WC `[1.300, 2.700] mm`)

1. Clamp the Shore-60A silicone wiper lip onto d02_scraper_blade_bar.dxf using FJ-D02-04 M5x14 A4 hardware at 3.5 N*m. Hang the scraper and SCRP_M from the belt side plates on its Ø24 mm shaft, never from the chassis, where it would push the belt up. Adjust slotted mounts for 1.20 mm preload against return slats at Z=167 mm (TS-D02-03).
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

1. Install the 4x d02_load_cell_isolation_mount corner feet. Their recesses stay empty, because the deck switches sit under the belt.
2. Torque perimeter 28 mm stanchions & upper guard rails to side skirts using FJ-D02-02 M6x20 A4 hardware at 6.0 N*m.
3. Fasten both stepped 6 mm polycarbonate splash guards (d02_splash_guard_panel.dxf) with EPDM bonded washers using FJ-D02-03 at 2.8 N*m (avoid over-torquing polycarbonate).
4. Anchor ASTM-F2057 rear wall anti-tip brackets using FJ-D02-05 M8x60 A4 structural anchors at 12.0 N*m prior to any static proof loading.

### Stage 6 (`STG-D02-06`): DIN Rail Enclosure, TB1-TB4 Terminal Strips, IEC Class II PSU & Relays

1. Mount IP54 rear electrical enclosure completely outside and above the washdown splash plane with downward cable-gland drip loops.
2. Snap TB1 (barriered AC mains), TB2 (24 V SELV main), TB3 (red STO safety), TB4 (sky-blue switched actuators), IEC Class II 24 V 12 A SELV PSU, the force-guided KEST1, KSAFE1 and KWALK1 relays, and KCMD1 and KCMD2 onto 35 mm DIN rail.
3. Install clear polycarbonate touch-safe barrier over TB1 mains terminals and affix qualified-review AC shock warning label.
4. Mount RST1 where the whole deck is in view and WKEY1 on the front rail. Tie the walk key to a cord that clips to the dog's harness.
5. Mount DIAL1 and LED1 beside WKEY1. Solder a 1.2 kOhm resistor in series at each end of the dial's track.

### Stage 7 (`STG-D02-07`): Point-to-Point Harness Termination (W-D02-01..W-D02-84) & Ferrule Tug Test

1. Crimp color-coded UL 1015/2464 wires W-D02-01 through W-D02-84 with properly sized bootlace ferrules (high-temp PTFE ferrules on W-D02-19..21) and perform a firm 20 N tug check on every terminal.
2. Wire the dual-channel loops of KSAFE1 (OCC1->KEST1->WKEY1 NC), KEST1 (PAW1) and KWALK1 (WKEY1 NO) through TB3:1..24, separated from 120 V AC mains (TB1) and 5 V LPS logic (TB2:7-13 and 25-47).
3. Wire the four deck switches in series: one contact of each between TB3:1 and TB3:2, the other between TB3:4 and TB3:5. Leave a loose loop in every cable to BELT_M, SPR_BRK and SCRP_M, so that none of them holds the belt up.
4. Shim the deck switches until nothing rocks. With the deck clean and dry, stand 0.9 kg on each corner of the belt, one corner at a time. Turn that corner's spring until its switch just opens, after 1 mm of travel at most. It must close again when the weight comes off.
5. Wire SPR_BRK from its own KSAFE1 and KWALK1 contacts at TB4:8 (W-D02-61 and W-D02-62), back through BELT_M:BRK_OUT at TB4:9 (W-D02-63). Fit the varistor across its coil, never a plain diode.
6. Verify TB4:5 (W-D02-19 -> TFUSE1:IN) and TB4:6 (TFUSE1:OUT -> W-D02-20 -> WASH_V) have ZERO bridge jumper, and confirm MCU1 connects exclusively via TB2:7-13 and 25-47. It has no wire to TB3, and only the Y32, complementary NC aux, and KCMD1/KCMD2 NO EDM status outputs reach it from the relays.

### Stage 8 (`STG-D02-08`): Pre-Power Multimeter Gates (PPG-D02-01..06) & Unmanned CTP-01..CTP-06 Qualification

1. With AC cord unplugged, pass all 6 Pre-Power Multimeter Safety Gates (PPG-D02-01 through PPG-D02-06) and record readings.
2. Energize via residential GFCI outlet only after qualified owner inspection; verify 24.0 V DC on TB2:1 and 0.0 V on TB4 until RST1 is pressed and let go, then 0.0 V on TB4 while 5.0 kg dummy ballast rests on deck with the walk key out.
3. Before every test, press each corner of the deck down on its own: KSAFE1 has to drop each time. Nothing else finds a deck switch that sticks closed.
4. Execute unmanned CTP-01 through CTP-06 using docs/D02_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).

## 6. What the MCU1 Software Must Do

[The reference code](../src/dog_machines/wash_controller.py) covers all of this but the heater and the light, and [a check](../src/dog_machines/wash_sweep.py) tries every order of events on it, including open and shorted status wires. It has never run on a controller. The times are guesses until a bench test sets them. The relays have to keep a dog safe without it.

- **Power-up.** Run nothing until `KEST1`, `KSAFE1` and `KWALK1` have read open at the same time. One that never does has a wire jammed on. After a restart in mid-use, that means pressing the E-stop and `RST1`.
- **Paired status wires.** Read both the `Y32` output and the NC auxiliary contact of `KEST1`, `KSAFE1` and `KWALK1`. If a pair reads the same (both high or both low), switch every output off immediately; if the mismatch lasts `50 ms` past contact stagger, latch a wire fault, forget any pending wash, light `LED1`, and run nothing until power is cycled.
- **Command-relay EDM.** Read the forcibly-guided NO contact (`33-34`) of `KCMD1` and `KCMD2` against whether any load command is on. While idle, refuse to start a load if either NO contact reads high; while commanding a load, both must close within `50 ms`. Any EDM mismatch lasting `50 ms` (such as a dormant welded NC contact, broken coil/diode-OR, or stuck-ON driver) latches a fault, lights `LED1`, and holds every load off until power is cycled.
- **Visit.** Count one when `KSAFE1` has read open for `5 s` while `KEST1` reads closed. A reset opens `KSAFE1` for only about 1 s.
- **Wash.** After a visit, wait until `KSAFE1` has read closed for `10 s`. Then run one wash: `BELT_M` and `SCRP_M` for `12 s`, then `BELT_M` and `WASH_V` for `22 s`. Drive the belt at `0.45 m/s`. Never run the two steps together.
- **Interruption.** If `KSAFE1` opens during a wash, switch every command off. Run the whole wash again after the next wait.
- **No surprise washes.** Forget the visit if `KEST1` opens or the power fails.
- **Blower and filter.** Forget the visit if `FAN1` has stopped or `DP1` shows a clogged filter before the wash starts. A wash under way finishes.
- **Walk.** Run `BELT_M` only while `KWALK1` reads closed, and only once `DIAL1` has read zero since it closed. The dial then sets the speed, up to `1.8 m/s`.
- **Dial.** `0.7 V` or less is zero, and `4.3 V` or more is full speed. Take a reading outside `0.25` to `4.7 V` as zero too. That is how a broken or shorted wire reads.
- **Impossible reading.** Run nothing while `KSAFE1` and `KWALK1` both read closed. The walk key opens one as it closes the other, so a wire is jammed on.
- **Heater.** Switch it off at `36 °C`, and whenever `TEMP1` reads open or shorted.
- **Fault light.** Light `LED1` while `FAN1` sends no speed pulses, `DP1` shows a clogged filter, or a paired status-wire or EDM fault is latched. Blower or filter faults skip washes; a latched wire or EDM fault stops everything.

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.build_manual --check
```
