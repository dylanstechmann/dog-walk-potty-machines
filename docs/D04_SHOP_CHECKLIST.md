# D04 Printable Shop Qualification Checklist (`CTP-01`–`CTP-06`, Unmanned Bench Only)

> **Honest Status Boundary:** Unmanned bench qualification runbook only (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Even a `6/6 PASS` bench run **never** authorizes live-animal operation.

## Pre-Run Sign-Off Header

- [ ] **Zero live dogs present** in test area (`zero_live_dogs_confirmed: true`)
- [ ] All Pre-Power Multimeter Safety Gates passed (`PPG-D04-01`..`PPG-D04-06`)
- **Operator ID:** `____________________` · **Date (UTC):** `____-__-__` · **Build Serial:** `____________`
- **Calibrated Instruments Used:** `____________________________________________________________`

## `CTP-01`–`CTP-06` Unmanned Bench Protocols (Synced to `bench_logs/d04_ctp_template.json`)

### [ ] CTP-01: Occupancy Interlock Zero-Motion Proof

- **Target Criteria:** Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash, and stays at 0 V until every command is off and the deck has been clear for >= 1000 ms; the loads that just open each deck switch add up to <= 4.5 kg
- **Verified Components:** `OCC1`, `KSAFE1`
- **OpenSCAD Bench Rig Fixtures:** `occupancy_dummy_ballast_cradle`, `sto_drop_timer_mount`
- **Calibrated Instruments:** 2-channel digital storage oscilloscope or optical drop timer (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `sto_drop_time_ms` (Hardware STO relay drop time (OCC1 -> KSAFE1)) | `max` `25.0` | `ms` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `dom_act_residual_v` (Residual DOM-ACT rail voltage under forced MCU wash/gate command) | `max` `0.5` | `V` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `ballast_mass_kg` (4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock) | `range` `[5.0, 6.0]` | `kg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `corner_trip_sum_kg` (Smallest weight that opens each deck switch from right above it, all 8 added up) | `max` `4.5` | `kg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `corner_trip_travel_mm` (Furthest that a corner of the deck sinks before its switch opens) | `max` `1.0` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `every_corner_both_channels` (Each of the 8 corners, pressed on its own, opens both STO channels and closes them again) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `restart_dwell_ms` (DOM-ACT rail off-time after the ballast lifts clear, every MCU command off) | `min` `1000.0` | `ms` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `rocking_ballast_rail_zero` (DOM-ACT rail stays at 0 V while the ballast is rocked on and off the deck, every MCU command off) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `stuck_command_rail_zero` (DOM-ACT rail stays at 0 V for 10 s after the ballast lifts clear, MCU wash command held on) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `kcmd_single_bypass_rail_zero` (DOM-ACT rail stays at 0 V with MCU wash command held on when KCMD1 NC is jumpered shut alone, and again when KCMD2 NC is jumpered shut alone) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `paired_status_fault_latches_off` (Breaking or shorting any one paired status wire to +24 V lights LED1 and holds every wash load off until power is cycled) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `kcmd_edm_fault_latches_off` (Blocking or opening KCMD1:33-34 or KCMD2:33-34 NO EDM readback (or shorting it to +24 V) lights LED1 and latches every wash load off within 50 ms until power is cycled) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-02: Paw/Tail Pinch & Slat-Gap Gauge Proof

- **Target Criteria:** <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance
- **Verified Components:** `PORT1`, `GATE_M`
- **OpenSCAD Bench Rig Fixtures:** `paw_pinch_go_nogo_gauge`
- **Calibrated Instruments:** Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `max_slat_gap_mm` (Maximum measured curved slat gap along booth walking deck) | `max` `3.5` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `nogo_4mm_probe_blocked` (4.0 mm paw-pinch no-go blade rejected across all gaps) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `roller_apron_probe_blocked` (12 mm roller-apron probe blocked at front/rear pinch points) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-03: Mains Power-Loss Safe-Stop Proof

- **Target Criteria:** Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns and after the E-stop is released, until RST1 is pressed and let go
- **Verified Components:** `PSU1`, `LOUV1`, `KEST1`, `RST1`
- **OpenSCAD Bench Rig Fixtures:** `sto_drop_timer_mount`
- **Calibrated Instruments:** High-speed optical/stopwatch timer (0.01 s res) on rooftop LOUV1 damper & rotary drum, GFCI switched outlet, multimeter on TB4

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `louver_fail_open_s` (Rooftop LOUV1 spring damper fail-open time (10->85 deg) on AC mains plug pull) | `max` `0.4` | `s` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `drum_return_time_s` (Torsion-spring rotary odor drum closure time on AC mains plug pull) | `max` `0.5` | `s` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `unintended_coast_zero` (Zero unintended crush/coast motion and open portal clear on power loss) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `rail_zero_until_reset` (DOM-ACT rail stays at 0 V after the E-stop is released and after mains power returns, until RST1 is pressed and let go) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-04: 40 C Thermal Cutoff & Splash Barrier Proof

- **Target Criteria:** Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay
- **Verified Components:** `TFUSE1`, `WASH_V`
- **OpenSCAD Bench Rig Fixtures:** `thermal_and_splash_probe_bracket`
- **Calibrated Instruments:** Calibrated K-type thermocouple meter (+/- 0.5 C), 500 mL graduated cylinder + saline water, moisture strips in PSU bay

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `thermal_cutoff_trip_c` (Series mechanical bimetallic TFUSE1 cutoff trip temperature) | `max` `40.0` | `C` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `splash_test_volume_ml` (Calibrated funnel saline splash volume poured over booth grate & walls) | `min` `500.0` | `mL` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `psu_bay_liquid_ingress_zero` (Zero moisture ingress detected in 24 V SELV PSU & STO bay) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-05: Negative-Pressure Odor Capture Proof

- **Target Criteria:** Inward smoke-tracer draw into carbon plenum at rated 80 CFM target
- **Verified Components:** `FAN1`
- **OpenSCAD Bench Rig Fixtures:** `smoke_tracer_plenum_shroud`
- **Calibrated Instruments:** Calibrated vane/hot-wire anemometer (0.05 m/s res), theatrical/HVAC smoke pencil, Class-2 SPL acoustic meter (dBA)

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `inward_face_velocity_mps` (Anemometer inward capture draw across 6 booth relief slots (80 CFM HEPA+carbon)) | `min` `0.25` | `m/s` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `smoke_backflow_zero` (Zero visible smoke-tracer escape outside open walk-in portal at 80 CFM) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-06: Tip/Slide & Anchor Structural Load Proof

- **Target Criteria:** Static 1.5x max dog load (72.0 kg) with < 3 deg tilt (heavy gravity base with lockable transport casters)
- **Verified Components:** `LOUV1`
- **OpenSCAD Bench Rig Fixtures:** `occupancy_dummy_ballast_cradle`
- **Calibrated Instruments:** Calibrated 72.0 kg deadweights (1.5x 48 kg cap), digital inclinometer (+/- 0.1 deg), caster-lock check, straightedge

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `static_proof_mass_kg` (Static 1.5x max-dog ballast deadweight on 4-paw cradle (72.0 kg)) | `min` `72.0` | `kg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `tilt_angle_deg` (Measured booth plinth tilt angle with casters locked under static proof load) | `max` `2.99` | `deg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `permanent_deformation_zero` (Zero permanent slat/rail/arch deformation after unload) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

## Deterministic Fail-Closed Grading Command

Copy the blank template, enter your measured bench values and instrument serials, and grade:

```bash
PYTHONPATH=src python3 -m dog_machines.bench_intake --template --machine d04 --out /tmp/d04_bench_run1.json
PYTHONPATH=src python3 -m dog_machines.bench_intake --grade /tmp/d04_bench_run1.json
# Exit codes: 0 = PASS (6/6), 2 = FAIL (>= 1 limit missed), 3 = INCOMPLETE (blank metrics remain)
```
