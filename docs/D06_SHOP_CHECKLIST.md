# D06 Printable Shop Qualification Checklist (`CTP-01`–`CTP-06`, Unmanned Bench Only)

> **Honest Status Boundary:** Unmanned bench qualification runbook only (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Even a `6/6 PASS` bench run **never** authorizes live-animal operation.

## Pre-Run Sign-Off Header

- [ ] **Zero live dogs present** in test area (`zero_live_dogs_confirmed: true`)
- [ ] All Pre-Power Multimeter Safety Gates passed (`PPG-D06-01`..`PPG-D06-06`)
- [ ] **Qualified commercial electrician pre-energization sign-off** (240 V AC GFCI washdown feed, 48 V/24 V isolation, & UV-C containment): `____________________` (License/ID)
- **Operator ID:** `____________________` · **Date (UTC):** `____-__-__` · **Build Serial:** `____________`
- **Calibrated Instruments Used:** `____________________________________________________________`

## `CTP-01`–`CTP-06` Unmanned Commercial Protocols (Synced to `machines/d06/safety-wiring.json`)

### [ ] CTP-01: Occupancy Interlock Zero-Motion Proof

- **Target Criteria:** Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash, and stays at 0 V until RST1 is pressed and let go with the tunnel clear and every command off
- **Verified Components:** `OCC1`, `KSAFE1`
- **OpenSCAD Bench Rig Fixtures:** none. **Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.**
- **Calibrated Instruments:** 2-channel digital storage oscilloscope (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight + light-curtain opaque test rod

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `sto_drop_time_ms` (KSAFE1 drop time under 5.0 kg pad or light-curtain trip) | `max` `25.0` | `ms` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `second_rst1_required` (KSAFE1 stays at 0 V after tunnel clears until RST1 is pressed and let go) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `kcmd_single_bypass_rail_zero` (Single welded KCMD1 or KCMD2 NC contact still blocks restart with command on) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `paired_status_fault_latches_off` (Broken or +24 V shorted paired status wire latches LED1 and blocks washes within 50 ms) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `kcmd_edm_fault_latches_off` (Blocked or shorted KCMD1/KCMD2 33-34 NO EDM readback latches LED1 and cuts loads within 50 ms) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-02: Paw/Tail Pinch & Slat-Gap Gauge Proof

- **Target Criteria:** <= 3.0 mm slat gap gauge pass + covered roller apron probe clearance
- **Verified Components:** `PULL1`, `CONV_M`
- **OpenSCAD Bench Rig Fixtures:** none. **Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.**
- **Calibrated Instruments:** Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine, feeler gauge set, pull-cord tension gauge

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `max_slat_gap_mm` (Max conveyor slat gap passes 3.0 mm gauge) | `max` `3.0` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `roller_apron_probe_blocked` (Covered roller aprons block 12 mm probe spine at both conveyor ends) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `pull_cord_trips_kest1` (Both tunnel-end PULL1 cords open KEST1 and stay latched until RST1) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-03: Mains Power-Loss Safe-Stop Proof

- **Target Criteria:** Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns and after the E-stop is released, until RST1 is pressed and let go; pulling the walk key stops the belt
- **Verified Components:** `PSU1`, `UV_SH`, `SPR_BRK`, `KEST1`, `RST1`, `WKEY1`, `KWALK1`
- **OpenSCAD Bench Rig Fixtures:** none. **Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.**
- **Calibrated Instruments:** Chalk/tape conveyor-travel scale (1 mm res), high-speed optical timer for SPR_BRK & UV_SH shutter closure, 240 V GFCI disconnect

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `sto_stopping_distance_mm` (SPR_BRK conveyor stop from 0.45 m/s wash speed on mains/PULL1 cut) | `max` `50.0` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `walk_key_stopping_distance_mm` (SPR_BRK conveyor stop from 2.2 m/s walk speed on WKEY1 pull (analytical ~292.1 mm; unmeasured)) | `max` `350.0` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `brake_grip_time_ms` (Optical-timer SPR_BRK shaft grip delay after 24 V drop (assumed <= 31 ms; unmeasured)) | `max` `31.0` | `ms` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `uv_shutter_close_time_ms` (Optical-timer UV_SH opaque shutter full closure time on mains/OCC1 drop (assumed <= 120 ms; unmeasured)) | `max` `120.0` | `ms` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `rail_zero_until_reset` (TB4 stays at 0 V after mains returns and after PULL1 release until RST1 is pressed and let go) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `walk_key_wash_rail_zero` (Inserting WKEY1 holds KSAFE1 wash/macerator/UV-C rail (TB4:3-6) at 0 V) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `uv_shutter_fails_closed` (UV_SH opaque shutter snaps fully closed on mains loss or OCC1 trip) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `dial_zero_required_walk` (Inserting WKEY1 with DIAL1 turned up holds CONV_M at 0 V until DIAL1 returns to zero) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-04: 40 C Thermal Cutoff & Splash Barrier Proof

- **Target Criteria:** Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay
- **Verified Components:** `TFUSE1`, `UVC_H`
- **OpenSCAD Bench Rig Fixtures:** none. **Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.**
- **Calibrated Instruments:** Calibrated K-type thermocouple meter (+/- 0.5 C), commercial washdown spray test + moisture strips in IP65 electrical bay

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `thermal_cutoff_trip_c` (Series mechanical TFUSE1 opens UVC_H heater branch by 40.0 C) | `max` `40.0` | `C` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `psu_bay_liquid_ingress_zero` (Zero liquid ingress into IP65 electrical bay during commercial washdown test) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-05: Negative-Pressure Odor Capture Proof

- **Target Criteria:** Inward smoke-tracer draw into carbon plenum at rated 120 CFM target
- **Verified Components:** `FAN1`
- **OpenSCAD Bench Rig Fixtures:** none. **Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.**
- **Calibrated Instruments:** Calibrated vane/hot-wire anemometer (0.05 m/s res), HVAC smoke pencil across tunnel entry/exit portals

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `inward_face_velocity_mps` (Anemometer inward portal face velocity under 120 CFM commercial exhaust) | `min` `0.25` | `m/s` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `smoke_backflow_zero` (120 CFM exhaust maintains inward smoke draw at tunnel portals) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `fan_tach_fault_blocks_wash` (Stopped FAN1 tach lights LED1 and prevents new wash cycles) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-06: Tip/Slide & Anchor Structural Load Proof

- **Target Criteria:** Static 1.5x max dog load (97.5 kg) with < 3 deg tilt (bolted commercial floor flanges)
- **Verified Components:** `UV_SH`
- **OpenSCAD Bench Rig Fixtures:** none. **Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.**
- **Calibrated Instruments:** Calibrated 97.5 kg deadweights (1.5x 65 kg cap), digital inclinometer (+/- 0.1 deg), concrete-anchor torque wrench (M12x100)

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `tilt_angle_deg` (Tunnel tilt under 97.5 kg (1.5x 65 kg) static deck proof load on M12 concrete anchors) | `max` `2.99` | `deg` | `________` | `[ ] P / [ ] F` |

## Commercial Qualification Boundary

D06 is a Tier C commercial concept study with no residential `bench_intake` template (`bench_logs/d06_ctp_template.json` is intentionally omitted). Record measured commercial bench values, qualified electrician sign-off, and independent UV-C radiometry separately; no bench run authorizes live-animal use.
