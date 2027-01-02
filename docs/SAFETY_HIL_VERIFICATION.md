# Deterministic `1 ms` Safety-State & Fault-Injection HIL Verification (`D01`–`D06`)

> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). These results prove deterministic software-simulated interlock behavior only and **never** replace unmanned physical `CTP-01`–`CTP-06` bench qualification.

- **Tick Resolution:** `1 ms` (`1 s` lumped thermal/stack cadence on `HIL-08` `20 min` copper eddy-disc & `HIL-16` `60 s` stack runs) · **Scenarios:** **`36/36`** (`ALL_36_SIMULATED_PASS`)
- **Ledger:** [`machines/safety-hil-report.json`](../machines/safety-hil-report.json)

![D01 Rear Potty-Dock Slat-Mill 1 ms HIL Timing Waveforms](manuals/d01_hil_timing_diagram.svg)

![D02 Deterministic 1 ms HIL Timing Waveforms](manuals/d02_hil_timing_diagram.svg)

![D03 Wall-Mount Fold-Away 1 ms HIL Timing Waveforms](manuals/d03_hil_timing_diagram.svg)

![D04 Enclosed Carbon-Pod Booth 1 ms HIL Timing Waveforms](manuals/d04_hil_timing_diagram.svg)

![D06 commercial tunnel interlocks and shutter travel](manuals/d06_hil_timing_diagram.svg)

## Reading the commercial tunnel traces

D06 runs `HIL-18`–`HIL-24` and `HIL-30` start with an energized load and change a single input at `20 ms`; `HIL-33` starts idle with `KCMD1` NC welded shut and commands `CONV_M` at `20 ms` to exercise runtime EDM; `HIL-34` turns `CONV_M` off at `20 ms` with `CONV_M:BRK_OUT` stuck closed and trips `PULL1` at `40 ms`; `HIL-35` shorts `KSAFE1:52` NC status to `+24 V` ahead of a queued wash; and `HIL-36` inserts `WKEY1` with `DIAL1` already turned up. The [D06 netlist](../machines/d06/safety-wiring.json) supplies the `25 ms` relay target and the `40 °C` thermal limit. The following parameters are simulation assumptions.

- The model uses an isolated `48 V` conveyor drive (`CONV_M`) and a `24 V` wash, brake (`SPR_BRK`), and control supply. A pad, curtain or pull cord starts a `14 ms` relay delay. The relay stays open after a `40 ms` pull or curtain pulse ends. Only mains loss cuts the separate fan rail.
- `HIL-23`, `HIL-24` and `HIL-30` try to restart the conveyor while its command is stuck on. `HIL-23` resets a pull cord. `HIL-24` pulls the walk key, waits for the dog to leave, presses reset and puts the key back. `HIL-30` repeats `HIL-23` with `KCMD1` NC welded shut to verify `KCMD2` in series still holds `KWALK1` open even when `MCU1` is frozen.
- `HIL-33` monitors the forcibly-guided NO EDM contacts (`KCMD1:33-34`, `KCMD2:33-34`) with an assumed `10 ms` relay switch time. When `CONV_M` is commanded at `20 ms` with `KCMD1` NC welded shut, healthy `KCMD2:33-34` closes at `30 ms` while `KCMD1:33-34` stays mechanically open; `MCU1` latches an EDM fault and `LED1` at `50 ms` (`t=70 ms`), cuts `CONV_M` to `0 V`, and blocks a retry at `140 ms`.
- `HIL-34` tests the `16.0 N·m` `24 V` `SPR_BRK` conveyor brake (`35.46 kg` belt+rollers, `12.534 m/s²`, assumed `31 ms` grip delay) with `CONV_M:BRK_OUT` stuck closed (`FMEA-D06-10`): MCU1 turns `CONV_M` off at `20 ms` (healthy control drops `SPR_BRK` to `0 V` at `20 ms`, whereas stuck `BRK_OUT` holds `24 V`); `PULL1` at `40 ms` opens dedicated `KEST1`/`KWALK1` contacts in `14 ms`, stopping from `2.2 m/s` in `293.18 mm <= 350 mm` (`1 ms` sim; `~292.1 mm` continuous) and from `0.45 m/s` wash speed in `28.55 mm <= 50 mm` (`~28.3 mm` continuous).
- `HIL-35` runs the D06 `wash_controller.step()` rules on `D06PlantSim` and shorts `KSAFE1:52` NC status to `+24 V` at `20 ms` (clearing at `120 ms`); `MCU1` latches `LED1` in `50 ms` and holds `MAC_P`/`UVC_H` at `0 V` (vs `24 V` in a sound-wire control).
- `HIL-36` inserts `WKEY1` at `20 ms` while `DIAL1` reads `3.4 V` (`75%`); `MCU1` holds `CONV_M` at `0 V` until `DIAL1` returns to `0.5 V` (`0%`) at `80 ms` and turns up again at `120 ms`.
- The heater short drives a linear `5 °C/s` rise from `36 °C` to a modeled `39.6 °C` fuse trip. Temperature is held after the trip. The model omits residual heat and water flow.
- The spring shutter travels linearly for `120 ms` after hood power drops. The closure time includes any relay delay. No shutter deadline is specified in the netlist.

CTP links identify related components. These traces cover electrical isolation, modeled brake deceleration, and illustrative travel only. They cannot establish UV shielding or exposure, physical brake grip timing, pinch clearance, water ingress protection or physical qualification.

## When a relay closes again

Every machine uses the same [relay model](../src/dog_machines/safety_relay.py). The first open input commits the relay to drop after `14 ms`, so a contact bounce cannot postpone or cancel it. The wiring document lists [what opens and closes each relay](SAFETY_SCHEMATICS_AND_SUB_BOMS.md#3-what-opens-and-closes-each-relay). A relay that feeds a load stays open while any actuator command is on.

- **KEST1** closes only as RST1 is let go. A button that is held down or shorted resets nothing.
- **KSAFE1** on D01–D04 closes by itself once every input has stayed healthy for `1000 ms` with the commands off. Any open input starts the count again. A welded OCC1 contact latches it open until the run ends.
- **KWALK1** closes without a hold when the walk key is in and the commands are off.

The hold is an assumption. A dog that hops `0.30 m` is off the pad for `2 × √(2h / g) = 0.49 s`, and the hold allows twice that. `CTP-01` asks for it to be timed on a bench.

The [timing sweep](../src/dog_machines/hil_sweep.py) runs `3,082` cases each on D01 and D04, `3,150` on D02 and `5,688` on D03. It works out the expected state of every relay from the scheduled inputs alone.

| Cases | IDs | Covers |
|---|---|---|
| `overlap` | `1`–`2610` | Weld, early bounce, second interlock and mains loss in combination (Wave 21) |
| `late_bounce` | `2611`–`2830` | One bounce of `1`, `2`, `14` or `25 ms`, starting `3 ms` or more into the visit |
| `chatter` | `2831`–`2950` | Bounces that repeat until the dog leaves |
| `recovery` | `2951`–`2986` | The full hold with every command stuck on, plus a new visit, interlock trip or mains loss during it |
| `restart` | `2987`–`3031` | The same runs with the commands off, then commands that stop or return as the hold ends |
| `reset` | `3032`–`3066` | An E-stop release with RST1 let go early, on time, late or never |
| `walk` | `3067`–`3122` | D02 only. The walk key is pulled, bounces or goes back in around a dog on the belt |
| `estop` | `3067`–`5664` | D03 only. Every earlier interlock trip on the E-stop, then the E-stop and the fold switch together |
| `kcmd_weld` | `3067`–`3082` | D01 and D04. Single welded `KCMD1` or `KCMD2` NC contact during dwell, E-stop reset, mains loss and `OCC1` weld |
| `kcmd_weld` | `3123`–`3150` | D02 only. Single welded `KCMD1` or `KCMD2` NC contact across dwell, E-stop reset, mains loss, `OCC1` weld and walk-key trips |
| `kcmd_weld` | `5665`–`5688` | D03 only. Single welded `KCMD1` or `KCMD2` NC contact across dwell, fold/E-stop reset, mains loss and `OCC1` weld |

In the first six groups the interlock on D03 is its fold switch, as it was before the E-stop was added.

## What starts a wash

On D01–D04 and D06, only a visit that ends by itself starts a wash (on D06, after an operator inspects the clear tunnel and presses `RST1`, and only once `KSAFE1` or `KWALK1` has closed since `KEST1` closed so pauses between `RST1` presses never count as a visit). A reset, a power cut, a lowered deck, a repaired blower, or a broken or `+24 V`-shorted status or EDM wire starts nothing. [The wash rules](../src/dog_machines/wash_controller.py) read every relay (`KEST1`, `KSAFE1`, `KWALK1`) and D03's fold switch (`STOW1`) as a complementary NO/NC pair and continuously compare the forcibly-guided `KCMD1:33-34` and `KCMD2:33-34` NO EDM contacts against `MCU1`'s commanded load state, sharing a `50 ms` leaky-bucket mismatch tolerance before latching a `wire_fault` and lighting `LED1` (any `KEST1` or `STOW1` disagreement wipes pending visits immediately on the first tick, and any pair disagreement restarts the clear-deck wait; `HIL-31`, `HIL-32`, `HIL-33`, `HIL-35`, and `HIL-36` trace status, EDM, and `DIAL1` rules at `1 ms`). Section 6 of each build manual puts the rules in words.

| Machine | The wash, once the deck has been clear for `10 s` |
|---|---|
| D01 | `GATE_M` for `5 s`, then `WASH_V` for `20 s` |
| D02 | `BELT_M` and `SCRP_M` for `12 s`, then `BELT_M` and `WASH_V` for `22 s` |
| D03 | `GATE_M` for `5 s`, then `MIST_V` for `20 s` |
| D04 | `GATE_M` for `5 s`, then `WASH_V` for `20 s` |
| D06 | `CONV_M` and `MAC_P` for `15 s`, then `CONV_M` and `UVC_H` for `25 s` |

[The wash sweep](../src/dog_machines/wash_sweep.py) tries the rules on the relay model above. From power-up, it follows every order of dogs, resets, E-stops, walk key and dial moves, deck folds, power cuts, controller restarts and blower faults, and injects both open-circuit breaks AND `+24 V` shorts on every paired status wire and both `KCMD1`/`KCMD2` EDM wires from every reachable state. It works out what should run from the events alone. Its ticks are coarse, so it settles the order of things. The unit tests check the times on the 1 ms models.

## How far the D02 and D06 belts run on

On both D02 (`8 N·m`, `26.19 kg`, `8.485 m/s²`) and D06 (`16 N·m`, `35.46 kg`, `12.534 m/s²`), the relay takes `14 ms` to open, then `SPR_BRK` takes `31 ms` to grip. The models keep the belt at full speed until then; the residential timing sweep (`hil_sweep.py`, covering `D01`–`D04`, whereas `wash_sweep.py` covers `D01`–`D04` and `D06`) fails any D02 case where the belt is not slowing after that. The [D02 engineering pack](D02_BENCH_PROTOTYPE.md) allows the relay its full `25 ms`, so its distances are longer.

`CTP-03` limits the stop from `0.45 m/s` wash speed to `50.0 mm` on both D02 and D06, and sets D06's `2.2 m/s` walk-speed target at `350.0 mm` (`HIL-34` simulates `293.18 mm`; analytical continuous `~292.1 mm`). On D02, the limit for `1.8 m/s` is the pack's own estimate, so that limit moves whenever the estimate does. Nothing independent says how far is safe. The `31 ms` comes from one `8 N·m` brake's datasheet, where it is an average for a 205 V coil. Both D02's and D06's coils are 24 V (and a larger 16 N·m brake can grip slower), so physical grip timing remains unmeasured.

## Gaps in the model

- **Control software.** The wash rules have never run on a controller, and their wash times and `50 ms` switching-stagger window are unmeasured guesses. Nothing warns a person before a wash starts.
- **Remaining status-wire edge cases.** Complementary NO/NC pairs now catch every single open circuit or `+24 V` short on `KEST1`, `KSAFE1`, `KWALK1` and `STOW1` (and `DIAL1`'s end resistors catch open/short dial wires), but a short-to-`0 V` across `DP1` can still mask a clogged filter, and simultaneous double faults across both wires of a pair are not modeled.
- **D06 commercial boundaries.** D06 has a complete dual-rail (`48 V` / `24 V`) harness manual, `16 N·m` `SPR_BRK` conveyor brake model (`HIL-34`), paired NO/NC status monitoring (`HIL-35`), `DIAL1` zero-start guard (`HIL-36`), and bounded `wash_sweep` verification, but `hil_sweep.py` covers residential `D01`–`D04` only, UV-C shielding/exposure, commercial plumbing/macerator flow, and physical brake grip timing remain unmeasured, and D06 has no residential DXF/bench-intake pack.
- **Command-relay EDM timing assumptions.** `KCMD1` and `KCMD2` are independent IEC 61810-3 Class A force-guided relays in series, so any single welded NC contact still blocks restart even if `MCU1` is frozen (`HIL-28`–`HIL-30` and `kcmd_weld`), and runtime EDM on `33-34` NO now latches `LED1` and cuts every command within `50 ms` on a dormant weld, open diode-OR coil feed, or shorted EDM wire (`HIL-32`, `HIL-33`, and `wash_sweep.py`). Both the `10 ms` relay operate/release time and `50 ms` EDM window are unmeasured simulation assumptions pending physical bench testing (`PPG-*-06` and `CTP-01` `kcmd_edm_fault_latches_off`), and a simultaneous double weld across both relays is outside single-fault scope.
- **Relay choice.** A stock safety relay may switch on sooner than the hold allows. The [Pilz PNOZ s4](https://www.pilz.com/download/open/PNOZ_s4_Operat_Man_21396-EN-16.pdf) switches on within `300 ms` in automatic start mode, so it would need an added delay.
- **Walk key.** Nothing checks that the key is clipped to the dog. A key left in its slot keeps the belt enabled.

## Fault-Injection Matrix (`HIL-01`–`HIL-36`)

| ID | Machine | FMEA / CTP | Fault Injected | Simulated Metrics (`unmeasured` hardware) | Verdict |
|---|---|---|---|---|---|
| **HIL-01** | **D02** | `FMEA-D02-01` / `CTP-01` | MCU1 forces continuous wash/scraper command while 5.0 kg ballast lands at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_wash_power_w=0.0`, `post_drop_scraper_power_w=0.0` | **`SIM_PASS`** |
| **HIL-02** | **D02** | `FMEA-D02-02` / `CTP-02 / CTP-03` | PAW1 dual-NC apron/E-stop opens at t=20 ms while belt indexes at 0.45 m/s | `sto_stopping_distance_mm=31.51`, `final_belt_speed_mps=0.0`, `dom_act_residual_v=0.0` | **`SIM_PASS`** |
| **HIL-03** | **D02** | `FMEA-D02-03` / `CTP-03` | AC mains lost at t=20 ms during both 0.45 m/s wash index (CTP-03) and max 1.80 m/s trot with a dog on the deck and the walk key in | `wash_index_stopping_distance_mm=26.11`, `trot_stopping_distance_mm=263.07`, `final_psu_voltage_v=0.0`, `dom_act_residual_v=0.0`, `final_belt_speed_mps=0.0` | **`SIM_PASS`** |
| **HIL-04** | **D02** | `FMEA-D02-04` / `CTP-04` | 140 W rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.809`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-05** | **D02** | `FMEA-D02-05` / `CTP-05` | FAN1 tachometer drops to 0 RPM for 5.0 s while wash cycle is requested | `wash_queue_blocked=True`, `blocked_wash_power_w=0.0`, `sump_odor_5s_ppm=1.6` | **`SIM_PASS`** |
| **HIL-06** | **D02** | `FMEA-D02-01` / `CTP-01` | OCC1 Ch1 welded closed while Ch2 opens on 5.0 kg dog at t=20 ms; dog exits at t=60 ms | `cross_fault_latched=True`, `dom_act_residual_v=0.0`, `post_exit_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-07** | **D05** | `FMEA-D05-01` / `CTP-01` | 150 N pedal force ramped 0->50 ms & held 100 ms while 5.0 kg ballast occupies curved deck | `electrical_power_w=0.0`, `sim_duration_ms=150`, `pedal_abuse_force_n=150.0`, `drum_rotation_deg=0.03`, `latch_shear_sf=13.79` | **`SIM_PASS`** |
| **HIL-08** | **D05** | `FMEA-D05-04` / `CTP-06` | Abrupt mid-stroke pedal release from 90 deg (1 ms loop) + sustained 20 min 45 W spin (1 s thermal cadence) | `electrical_power_w=0.0`, `drum_return_time_s=0.232`, `eddy_disc_peak_temp_c=40.37`, `spin_duration_min=20.0` | **`SIM_PASS`** |
| **HIL-09** | **D03** | `FMEA-D03-01` / `CTP-01` | MCU1 forces continuous GATE_M + MIST_V command while 5.0 kg ballast lands on D03 deck at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_gate_power_w=0.0`, `post_drop_mist_power_w=0.0` | **`SIM_PASS`** |
| **HIL-10** | **D03** | `FMEA-D03-05` / `CTP-03` | Both splash wings swung in, then the hinged deck unlatched & lifted through its full 88 deg stow stroke mid-rinse at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_mist_power_w=0.0`, `final_fold_angle_deg=88.0`, `peak_fold_rate_deg_s=35.27` | **`SIM_PASS`** |
| **HIL-11** | **D03** | `FMEA-D03-04` / `CTP-04` | 105 W D03 mist-rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=6.739`, `post_trip_mist_power_w=0.0` | **`SIM_PASS`** |
| **HIL-12** | **D01** | `FMEA-D01-01` / `CTP-01` | MCU1 forces continuous GATE_M + WASH_V command while 5.0 kg ballast lands on D01 deck at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_gate_power_w=0.0`, `post_drop_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-13** | **D01** | `FMEA-D01-03` / `CTP-03` | 120 V AC mains unplugged at t=20 ms while rotary drum is open 90 deg and slat deck spins at 1.6 m/s | `drum_return_time_s=0.232`, `mag_brake_coast_stop_s=0.266`, `dom_act_residual_v=0.0`, `final_deck_speed_mps=0.0` | **`SIM_PASS`** |
| **HIL-14** | **D01** | `FMEA-D01-04` / `CTP-04` | 143 W D01 under-dock rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.405`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-15** | **D04** | `FMEA-D04-01` / `CTP-01` | MCU1 forces continuous GATE_M + WASH_V command while 5.0 kg ballast lands on D04 deck at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_gate_power_w=0.0`, `post_drop_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-16** | **D04** | `FMEA-D04-05` / `CTP-03` | 120 V AC mains & 80 CFM turret blower lost at t=20 ms with LOUV1 at 10 deg, drum open 90 deg, and 48 kg dog inside booth | `louver_open_time_s=0.201`, `final_louver_deg=85.0`, `drum_return_time_s=0.232`, `mag_brake_coast_stop_s=0.266`, `peak_co2_rise_ppm=156.4`, `peak_temp_rise_c=2.08`, `dom_act_residual_v=0.0` | **`SIM_PASS`** |
| **HIL-17** | **D04** | `FMEA-D04-04` / `CTP-04` | WASH_V heater MOSFET shorted closed at 155 W while MCU1 thermistor stays frozen at 28 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.195`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-18** | **D06** | `FMEA-D06-01` / `CTP-01` | A 5 kg ballast trips one pad while MCU1 holds rinse and macerator on. | `sto_drop_time_ms=14`, `post_drop_ksafe_v=0` | **`SIM_PASS`** |
| **HIL-19** | **D06** | `FMEA-D06-02` / `CTP-02` | The exit cord trips PULL1 for 40 ms while the conveyor walks a dog. | `sto_drop_time_ms=14`, `post_drop_kwalk_v=0`, `post_drop_brake_v=0` | **`SIM_PASS`** |
| **HIL-20** | **D06** | `FMEA-D06-03` / `CTP-03` | PSU1 loses mains power while the hood supply is on and UV_SH is open. | `sto_drop_time_ms=0`, `post_drop_ksafe_v=0`, `shutter_travel_ms=120`, `fault_to_closed_ms=120` | **`SIM_PASS`** |
| **HIL-21** | **D06** | `FMEA-D06-04` / `CTP-04` | A short forces heating despite the thermostat's off command at 36 C. | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_ms=720`, `post_trip_rinse_v=0` | **`SIM_PASS`** |
| **HIL-22** | **D06** | `FMEA-D06-05` / `CTP-01` | A simulated entry blocks the light curtain for 40 ms. Both floor pads stay clear. | `sto_drop_time_ms=14`, `post_drop_ksafe_v=0`, `shutter_travel_ms=120`, `fault_to_closed_ms=134` | **`SIM_PASS`** |
| **HIL-23** | **D06** | `FMEA-D06-06` / `CTP-03` | PULL1 trips and is released. RST1 is let go at 160 ms while MCU1 still holds the conveyor command on. | `sto_drop_time_ms=14`, `stuck_command_max_conv_v=0`, `kwalk1_closed_after_command_off_ms=1`, `new_command_conv_v=48` | **`SIM_PASS`** |
| **HIL-24** | **D06** | `FMEA-D06-07` / `CTP-03` | The walk key is pulled while the conveyor walks a dog. The dog leaves, RST1 is pressed and the key goes back in with the command still on. | `sto_drop_time_ms=14`, `stuck_command_max_conv_v=0`, `kwalk1_closed_after_command_off_ms=1` | **`SIM_PASS`** |
| **HIL-25** | **D02** | `FMEA-D02-07` / `CTP-03` | PAW1 trips at t=20 ms and is released at 300 ms. RST1 is let go at 1500 ms while MCU1 still holds the wash command on | `sto_drop_time_ms=14.0`, `max_dom_act_v_after_release=0.0`, `max_dom_act_v_after_reset=0.0`, `recovers_when_command_off=True` | **`SIM_PASS`** |
| **HIL-26** | **D02** | `FMEA-D02-08` / `CTP-03` | Walk key pulled at t=20 ms with a dog trotting at 1.8 m/s. The dog leaves at 300 ms and the key goes back in at 1400 ms while MCU1 still holds the belt command on | `sto_drop_time_ms=14.0`, `walk_key_stopping_distance_mm=284.67`, `max_belt_v_while_command_stuck=0.0`, `max_belt_speed_after_stop_mps=0.0`, `recovers_when_command_off=True` | **`SIM_PASS`** |
| **HIL-27** | **D03** | `FMEA-D03-07` / `CTP-03` | PAW1 trips at t=20 ms and is released at 300 ms with every command off. The mist command sticks on at 1450 ms, just before RST1 is let go at 1500 ms | `sto_drop_time_ms=14.0`, `max_dom_act_v_after_release=0.0`, `max_dom_act_v_after_reset=0.0`, `recovers_when_command_off=True` | **`SIM_PASS`** |
| **HIL-28** | **D02** | `FMEA-D02-11` / `CTP-03` | KCMD1 NC contact is welded shut while PAW1 trips at t=20 ms, releases at 300 ms, and RST1 is let go at 1500 ms with the wash command stuck on | `sto_drop_time_ms=14.0`, `max_dom_act_v_after_release=0.0`, `max_dom_act_v_after_reset=0.0`, `recovers_when_command_off=True`, `kcmd1_welded_closed=True` | **`SIM_PASS`** |
| **HIL-29** | **D02** | `FMEA-D02-11` / `CTP-03` | KCMD1 NC contact is welded shut while the walk key is pulled at t=20 ms (1.8 m/s trot), the dog leaves at 300 ms, and the key goes back in at 1400 ms with the belt command stuck on | `sto_drop_time_ms=14.0`, `walk_key_stopping_distance_mm=284.67`, `max_belt_v_while_command_stuck=0.0`, `max_belt_speed_after_stop_mps=0.0`, `recovers_when_command_off=True`, `kcmd1_welded_closed=True` | **`SIM_PASS`** |
| **HIL-30** | **D06** | `FMEA-D06-08` / `CTP-03` | KCMD1 NC contact is welded shut while PULL1 trips, releases, and RST1 is let go at 160 ms with CONV_M command stuck on. | `sto_drop_time_ms=14`, `stuck_command_max_conv_v=0`, `kwalk1_closed_after_command_off_ms=1`, `new_command_conv_v=48`, `kcmd1_welded_closed=True` | **`SIM_PASS`** |
| **HIL-31** | **D02** | `FMEA-D02-12` / `CTP-01` | KSAFE1 NC status wire shorts to +24 V at t=20 ms (before wash due at 80 ms) and clears at 120 ms | `control_wash_power_w=52.0`, `fault_latch_elapsed_ms=50.0`, `led1_fault_latched=True`, `blocked_wash_power_w=0.0`, `post_clear_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-32** | **D02** | `FMEA-D02-11` / `CTP-01` | KCMD1 NC is welded closed while idle; a queued wash starts at t=20 ms (mechanically blocking KCMD1:33-34 NO) | `kcmd1_welded_closed=True`, `control_wash_completed_without_fault=True`, `kcmd2_edm_close_ms=10.0`, `edm_latch_elapsed_ms=50.0`, `led1_fault_latched=True`, `post_latch_actuator_power_w=0.0` | **`SIM_PASS`** |
| **HIL-33** | **D06** | `FMEA-D06-08` / `CTP-01` | KCMD1 NC is welded closed while idle; MCU1 commands CONV_M on at 20 ms and retries at 140 ms. | `kcmd1_welded_closed=True`, `kcmd2_edm_close_ms=10`, `edm_latch_elapsed_ms=50`, `post_latch_conv_v=0`, `retry_blocked=True` | **`SIM_PASS`** |
| **HIL-34** | **D06** | `FMEA-D06-10` / `CTP-03` | MCU1 turns CONV_M off at 20 ms while CONV_M:BRK_OUT is stuck closed (holding 24 V on SPR_BRK); PULL1 then trips at 40 ms during the 2.2 m/s coast. | `sto_drop_time_ms=14`, `brake_grip_elapsed_ms=31`, `belt_stopped_at_ms=261`, `trot_stopping_distance_mm=293.18`, `wash_index_stopping_distance_mm=28.55`, `brake_out_stuck_on=True`, `healthy_control_brake_v_at_cmd_off=0`, `stuck_brake_v_at_cmd_off=24`, `final_belt_speed_mps=0.0`, `post_drop_brake_v=0` | **`SIM_PASS`** |
| **HIL-35** | **D06** | `FMEA-D06-11` / `CTP-01` | KSAFE1:52 NC status wire shorts to +24 V at 20 ms (before a queued wash at 80 ms) and clears at 120 ms. | `control_mac_v=24`, `fault_latch_elapsed_ms=50`, `led1_fault_latched=True`, `blocked_mac_v=0`, `post_clear_mac_v=0` | **`SIM_PASS`** |
| **HIL-36** | **D06** | `FMEA-D06-12` / `CTP-03` | WKEY1 is inserted at 20 ms while DIAL1 reads 3.4 V (75%). DIAL1 returns to 0.5 V (0%) at 80 ms and turns up again at 120 ms. | `kwalk1_closed_ms=21`, `max_conv_v_before_zero=0`, `dial_zeroed_at_ms=80`, `walk_started_at_ms=120`, `post_zero_conv_v=48` | **`SIM_PASS`** |

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.safety_hil --check
PYTHONPATH=src python3 -m dog_machines.hil_sweep --sweep
PYTHONPATH=src python3 -m dog_machines.hil_sweep --machine d03 --replay 2622
PYTHONPATH=src python3 -m dog_machines.wash_sweep
```
