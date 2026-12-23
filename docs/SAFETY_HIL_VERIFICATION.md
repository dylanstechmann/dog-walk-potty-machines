# Deterministic `1 ms` Safety-State & Fault-Injection HIL Verification (`D02` & `D05`)

> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). These results prove deterministic software-simulated interlock behavior only and **never** replace unmanned physical `CTP-01`–`CTP-06` bench qualification.

- **Tick Resolution:** `1 ms` · **Scenarios:** **`8/8`** (`ALL_8_SIMULATED_PASS`)
- **Ledger:** [`machines/safety-hil-report.json`](../machines/safety-hil-report.json)

![D02 Deterministic 1 ms HIL Timing Waveforms](manuals/d02_hil_timing_diagram.svg)

## Fault-Injection Matrix (`HIL-01`–`HIL-08`)

| ID | Machine | FMEA / CTP | Fault Injected | Simulated Metrics (`unmeasured` hardware) | Verdict |
|---|---|---|---|---|---|
| **HIL-01** | **D02** | `FMEA-D02-01` / `CTP-01` | MCU1 forces continuous wash/scraper command while 5.0 kg ballast lands at t=20 ms | `sto_drop_time_ms=14.0`, `dom_act_residual_v=0.0`, `post_drop_wash_power_w=0.0`, `post_drop_scraper_power_w=0.0` | **`SIM_PASS`** |
| **HIL-02** | **D02** | `FMEA-D02-02` / `CTP-02 / CTP-03` | PAW1 dual-NC apron/E-stop opens at t=20 ms while belt indexes at 0.45 m/s | `sto_stopping_distance_mm=15.94`, `final_belt_speed_mps=0.0`, `dom_act_residual_v=0.0` | **`SIM_PASS`** |
| **HIL-03** | **D02** | `FMEA-D02-03` / `CTP-03` | AC mains lost at t=20 ms during both 0.45 m/s wash index (CTP-03) and max 1.80 m/s trot | `wash_index_stopping_distance_mm=10.54`, `trot_stopping_distance_mm=207.27`, `final_psu_voltage_v=0.0`, `dom_act_residual_v=0.0`, `final_belt_speed_mps=0.0` | **`SIM_PASS`** |
| **HIL-04** | **D02** | `FMEA-D02-04` / `CTP-04` | 140 W rinse heater shorts ON continuously while MCU1 thermistor freezes at 22 C | `thermal_cutoff_trip_c=39.6`, `trip_elapsed_s=5.809`, `post_trip_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-05** | **D02** | `FMEA-D02-05` / `CTP-05` | FAN1 tachometer drops to 0 RPM for 5.0 s while wash cycle is requested | `wash_queue_blocked=True`, `blocked_wash_power_w=0.0`, `sump_odor_5s_ppm=1.6` | **`SIM_PASS`** |
| **HIL-06** | **D02** | `FMEA-D02-01` / `CTP-01` | OCC1 Ch1 welded closed while Ch2 opens on 5.0 kg dog at t=20 ms; dog exits at t=60 ms | `cross_fault_latched=True`, `dom_act_residual_v=0.0`, `post_exit_wash_power_w=0.0` | **`SIM_PASS`** |
| **HIL-07** | **D05** | `FMEA-D05-01` / `CTP-01` | 150 N downward pedal force applied while 5.0 kg dummy ballast occupies curved slat deck | `electrical_power_w=0.0`, `pedal_abuse_force_n=150.0`, `drum_rotation_deg=0.03`, `latch_shear_sf=13.8` | **`SIM_PASS`** |
| **HIL-08** | **D05** | `FMEA-D05-04` / `CTP-06` | Abrupt mid-stroke pedal release from 90 deg + sustained 20 min 45 W brisk trot spin | `electrical_power_w=0.0`, `drum_return_time_s=0.232`, `eddy_disc_peak_temp_c=40.37`, `spin_duration_min=20.0` | **`SIM_PASS`** |

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.safety_hil --check
```
