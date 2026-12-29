# Hardware Safety Schematics, Single-Fault FMEAs & Reconciled Sub-BOMs (`D01`–`D06`)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All wiring netlists, mechanical interlock diagrams, single-fault FMEAs, sub-BOM masses, and `CTP-01`–`CTP-06` bench-test protocols remain **analytical concepts pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`, `bench_measurements: []`).

## 1. Cross-Catalog Safety & Sub-BOM Summary

| ID | Safety Architecture | Reconciled Mass | CAD Parts | Unmodeled Fasteners (`cad_modeled: false`) | Electrical Parts | FMEA Cases | Hardware Schematic |
|---|---|---:|---:|---:|---:|---:|---|
| **D01** | `dual_channel_24v_sto_rear_dock` | `72.8 kg` (Δ `-0.03`) | `61` | `5` schedules | `17` rows | `8` | [SVG](schematics/d01_safety_schematic.svg) / [`safety-wiring.json`](../machines/d01/safety-wiring.json) |
| **D02** | `dual_channel_24v_sto_underdeck_washdown` | `95.2 kg` (Δ `-0.01`) | `82` | `4` schedules | `23` rows | `12` | [SVG](schematics/d02_safety_schematic.svg) / [`safety-wiring.json`](../machines/d02/safety-wiring.json) |
| **D03** | `dual_channel_24v_sto_wall_foldaway` | `59.0 kg` (Δ `+0.02`) | `60` | `7` schedules | `17` rows | `8` | [SVG](schematics/d03_safety_schematic.svg) / [`safety-wiring.json`](../machines/d03/safety-wiring.json) |
| **D04** | `dual_channel_24v_sto_enclosed_pod` | `116.3 kg` (Δ `-0.01`) | `62` | `5` schedules | `16` rows | `8` | [SVG](schematics/d04_safety_schematic.svg) / [`safety-wiring.json`](../machines/d04/safety-wiring.json) |
| **D05** | `zero_electronics_pure_mechanical_interlock` | `56.6 kg` (Δ `-0.04`) | `60` | `5` schedules | `0` rows | `5` | [SVG](schematics/d05_safety_schematic.svg) / [`safety-wiring.json`](../machines/d05/safety-wiring.json) |
| **D06** | `industrial_240v_sto_commercial_tunnel` | `197.6 kg` (Δ `+0.00`) | `76` | `2` schedules | `16` rows | `7` | [SVG](schematics/d06_safety_schematic.svg) / [`safety-wiring.json`](../machines/d06/safety-wiring.json) |

## 2. Flagship Contrast: `D02` Hardware-STO vs. `D05` Zero-Electronics Mechanical Interlock

### `D02` Under-Deck Washdown Belt (Automated Tier B Flagship)
![D02 Safety Schematic](schematics/d02_safety_schematic.svg)

### `D05` Zero-Electronics Passive Gravity-Slat Unit (0 W Track 2 Champion)
![D05 Safety Schematic](schematics/d05_safety_schematic.svg)

## 3. What Opens and Closes Each Relay

A relay that feeds a load never closes while an actuator command is on, so every restart needs a new command.

| Relay | Machines | Feeds | Opens when | Closes when |
|---|---|---|---|---|
| `KEST1` | D01–D04, D06 | `KSAFE1` and `KWALK1` | The E-stop, apron, portal bar or pull cord trips, or mains power fails | `RST1` is pressed and let go |
| `KSAFE1` | D01–D04, D06 | Every actuator | A dog is detected, `KEST1` opens, the walk key goes in, or the D03 deck unlatches | Every command is off and every input is healthy. D01–D04 also wait until the inputs have stayed healthy for `1000 ms`. D06 waits for a second press of `RST1` |
| `KWALK1` | D02, D06 | Only the walking belt | The walk key is pulled, or `KEST1` opens | The walk key is in and every command is off |

`MCU1` has a separate command for every actuator. `KCMD1` senses them all and blocks `KSAFE1` and `KWALK1` from closing while one is on. It cannot close either relay or hold one closed, and it is not safety-rated. Every command is a steady signal, because a relay like `KCMD1` could miss a pulsed one.

On D01–D04, `MCU1` also reads the status output of each relay, which is how it knows when to wash. It cannot switch a relay. [The simulation report](SAFETY_HIL_VERIFICATION.md#what-starts-a-wash) says what it waits for.

## 4. Buying the Electrical Parts

Each `sub-bom.json` lists every electrical part in the wiring diagram and harness, under the same name. The D01–D04 build manuals print that list with the rating each part needs. A check fails if a rating stops matching the wire harness, the start delay, the cutoff temperature or the brake's grip time. D06 has no harness yet, so its parts have no current ratings.

Five parts are easy to get wrong:

- **Relay contacts.** Each must carry 1.25 times its circuit's current at 24 V DC. That is `10` to `15 A` for `KEST1` and up to `9.4 A` for `KSAFE1`. Common safety relays carry less. A Pilz PNOZ s4 is rated for [6 A per contact](https://www.pilz.com/download/open/PNOZ_s4_Operat_Man_21396-EN-16.pdf). The [PNOZ s10 contact block](https://www.pilz.com/download/open/PNOZ_s10_Operat_Man_21402-EN-16.pdf) carries 12 A, which is still too little for `KEST1` on D02 and D04. For motors and other inductive loads its limit drops to 7.5 A. The belt brake gives D02's `KSAFE1` a fourth contact, and a PNOZ s4 has three. A [PNOZ s7 expansion](https://www.pilz.com/download/open/PNOZ_s7_Operat_Man_21399-EN-10.pdf) adds four, but they can take 30 ms to open, and this design allows `25 ms`.
- **Belt brake.** `SPR_BRK` must grip within `31 ms` of losing power. The 8 N·m [INTORQ BFK458](https://www.kendrion.com/fileadmin/user_upload/Downloads/Datasheets_Operating_instructions/Industrial_Brakes_INTORQ/operating-instructions-spring-applied-brake-BFK458.pdf) averages that with a 205 V coil, when a contact on its DC side cuts the power. D02's coil is 24 V, so ask the maker for that figure, and expect some brakes to be slower. The [D02 engineering pack](D02_BENCH_PROTOTYPE.md) gives the slowest brake that still stops in time. Put a varistor across the coil. With a plain diode instead, a brake can take [6 to 10 times longer](https://mayr.com.sg/wp-content/uploads/2025/03/IO_b.8.8.en_.pdf).
- **Main fuse.** The harness gives `F2` a size but not a type. The PNOZ s10 allows a quick-acting fuse of up to 16 A ahead of its contacts, but a slow one of only 10 A. A slow `F2` would be too big on D01, D02 and D04.
- **Thermal cutoff.** The simulated controller turns the heater off at 36 °C. `TFUSE1` must open by `40 °C` and stay open until someone resets it. That means a manual-reset part set to 38 °C and accurate to 2 °C. The [KSD301](http://www.mantech.co.za/Datasheets/Products/KSD301-H31-SERIES.pdf) and [AT-T24](https://www.alpha-therm.com/wp-content/uploads/2023/02/AT-T24-Series.pdf) datasheets offer 3 °C at best, but the AT-T24's maker takes custom orders. The AT-T24 was lab-tested at 10 A and 24 V DC. The KSD301 datasheet lists no DC rating.
- **Start delay.** `KSAFE1` must wait at least `1000 ms`. A timer can close before its setting, so set it longer. If a part inside it fails, a [PNOZ s9](https://www.pilz.com/download/open/PNOZ_s9_Operat_Man_21401-EN-16.pdf) can close 15% plus 20 ms early. Its 1 s setting then guarantees only 0.83 s, and its 1.5 s setting 1.25 s.

These figures come from the makers' datasheets. No part has been bought or tested.

## 5. Canine Test Protocol Traceability (`CTP-01`–`CTP-06` — All `unmeasured`)

| Test ID | Protocol Focus | Hardware Status |
|---|---|---|
| **CTP-01** | Occupancy Interlock Zero-Motion Proof (STO relay / mechanical weight latch) | `unmeasured` |
| **CTP-02** | Paw/Tail Pinch & Slat-Gap (`<= 3.5 mm`) Probe Clearance | `unmeasured` |
| **CTP-03** | Mains Power-Loss Safe-Stop / Torsion-Spring Fail-Closed Proof | `unmeasured` |
| **CTP-04** | `40 °C` Mechanical Thermal Cutoff & Splash/Liquid Containment Proof | `unmeasured` |
| **CTP-05** | Negative-Pressure Carbon Airflow / Passive Siphon Odor Seal Proof | `unmeasured` |
| **CTP-06** | `1.5×` Max Dog Load Tip/Slide & Wall-Anchor Structural Proof | `unmeasured` |

## 6. Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.sub_bom --check
PYTHONPATH=src python3 -m dog_machines.safety_wiring --check
```
