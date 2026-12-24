# Deterministic `1 ms` Safety-State & Fault-Injection HIL Verification (`D01`–`D05`, All 5 Residential Concepts)

> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). These results prove deterministic software-simulated interlock behavior only and **never** replace unmanned physical `CTP-01`–`CTP-06` bench qualification.

- **Tick Resolution:** `1 ms` (`1 s` lumped thermal/stack cadence on `HIL-08` `20 min` copper eddy-disc & `HIL-16` `60 s` stack runs) · **Scenarios:** **`17/17`** (`ALL_17_SIMULATED_PASS`)
- **Ledger:** [`machines/safety-hil-report.json`](../machines/safety-hil-report.json)

![D01 Rear Potty-Dock Slat-Mill 1 ms HIL Timing Waveforms](manuals/d01_hil_timing_diagram.svg)

![D02 Deterministic 1 ms HIL Timing Waveforms](manuals/d02_hil_timing_diagram.svg)

![D03 Wall-Mount Fold-Away 1 ms HIL Timing Waveforms](manuals/d03_hil_timing_diagram.svg)

![D04 Enclosed Carbon-Pod Booth 1 ms HIL Timing Waveforms](manuals/d04_hil_timing_diagram.svg)

## Fault-Injection Matrix (`HIL-01`–`HIL-17`)

| ID | Machine | FMEA / CTP | Fault Injected | Simulated Metrics (`unmeasured` hardware) | Verdict |
|---|---|---|---|---|---|
| **HIL-01** | **D02** | `FMEA-D02-01` / `CTP-01` | MCU1 forces continuous wash/scraper command while 5.0 kg ballast lands at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_wash_power_w=0.0`, `post_drop_scraper_power_w=0.0` | **`SIM_PASS`** |
| **HIL-02** | **D02** | `FMEA-D02-02` / `CTP-02 / CTP-03` | PAW1 dual-NC apron/E-stop opens at t=20 ms while belt indexes at 0.45 m/s | `sto_stopping_distance_mm=15.94`, `final_belt_speed_mps=0.0`, `dom_act_residual_v=0.0` | **`SIM_PASS`** |
| **HIL-03** | **D02** | `FMEA-D02-03` / `CTP-03` | AC mains lost at t=20 ms during both 0.45 m/s wash index (CTP-03) and max 1.80 m/s trot | `wash_index_stopping_distance_mm=10.54`, `trot_stopping_distance_mm=207.27`, `final_psu_voltage_v=0.0`, `dom_act_residual_v=0.0`, `final_belt_speed_mps=0.0` | **`SIM_PASS`** |
| **HIL-04** | **D02** | `FMEA-D02-04` / `CTP-04` | 140 W rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.809`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-05** | **D02** | `FMEA-D02-05` / `CTP-05` | FAN1 tachometer drops to 0 RPM for 5.0 s while wash cycle is requested | `wash_queue_blocked=True`, `blocked_wash_power_w=0.0`, `sump_odor_5s_ppm=1.6` | **`SIM_PASS`** |
| **HIL-06** | **D02** | `FMEA-D02-01` / `CTP-01` | OCC1 Ch1 welded closed while Ch2 opens on 5.0 kg dog at t=20 ms; dog exits at t=60 ms | `cross_fault_latched=True`, `dom_act_residual_v=0.0`, `post_exit_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-07** | **D05** | `FMEA-D05-01` / `CTP-01` | 150 N pedal force ramped 0->50 ms & held 100 ms while 5.0 kg ballast occupies curved deck | `electrical_power_w=0.0`, `sim_duration_ms=150`, `pedal_abuse_force_n=150.0`, `drum_rotation_deg=0.03`, `latch_shear_sf=13.79` | **`SIM_PASS`** |
| **HIL-08** | **D05** | `FMEA-D05-04` / `CTP-06` | Abrupt mid-stroke pedal release from 90 deg (1 ms loop) + sustained 20 min 45 W spin (1 s thermal cadence) | `electrical_power_w=0.0`, `drum_return_time_s=0.232`, `eddy_disc_peak_temp_c=40.37`, `spin_duration_min=20.0` | **`SIM_PASS`** |
| **HIL-09** | **D03** | `FMEA-D03-01` / `CTP-01` | MCU1 forces continuous GATE_M + MIST_V command while 5.0 kg ballast lands on D03 deck at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_gate_power_w=0.0`, `post_drop_mist_power_w=0.0` | **`SIM_PASS`** |
| **HIL-10** | **D03** | `FMEA-D03-05` / `CTP-03` | Hinged walking deck unlatched & lifted through full 88 deg stow stroke mid-rinse at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_mist_power_w=0.0`, `final_fold_angle_deg=88.0`, `peak_fold_rate_deg_s=39.43` | **`SIM_PASS`** |
| **HIL-11** | **D03** | `FMEA-D03-04` / `CTP-04` | 105 W D03 mist-rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=6.739`, `post_trip_mist_power_w=0.0` | **`SIM_PASS`** |
| **HIL-12** | **D01** | `FMEA-D01-01` / `CTP-01` | MCU1 forces continuous GATE_M + WASH_V command while 5.0 kg ballast lands on D01 deck at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_gate_power_w=0.0`, `post_drop_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-13** | **D01** | `FMEA-D01-03` / `CTP-03` | 120 V AC mains unplugged at t=20 ms while rotary drum is open 90 deg and slat deck spins at 1.6 m/s | `drum_return_time_s=0.232`, `mag_brake_coast_stop_s=0.266`, `dom_act_residual_v=0.0`, `final_deck_speed_mps=0.0` | **`SIM_PASS`** |
| **HIL-14** | **D01** | `FMEA-D01-04` / `CTP-04` | 143 W D01 under-dock rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.405`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-15** | **D04** | `FMEA-D04-01` / `CTP-01` | MCU1 forces continuous GATE_M + WASH_V command while 5.0 kg ballast lands on D04 deck at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_gate_power_w=0.0`, `post_drop_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-16** | **D04** | `FMEA-D04-05` / `CTP-03` | 120 V AC mains & 80 CFM turret blower lost at t=20 ms with LOUV1 at 10 deg, drum open 90 deg, and 48 kg dog inside booth | `louver_open_time_s=0.201`, `final_louver_deg=85.0`, `drum_return_time_s=0.232`, `mag_brake_coast_stop_s=0.266`, `peak_co2_rise_ppm=181.5`, `peak_temp_rise_c=1.82`, `dom_act_residual_v=0.0` | **`SIM_PASS`** |
| **HIL-17** | **D04** | `FMEA-D04-04` / `CTP-04` | WASH_V heater MOSFET shorted closed at 155 W while MCU1 thermistor stays frozen at 28 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.195`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.safety_hil --check
```
