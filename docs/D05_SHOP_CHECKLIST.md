# D05 Printable Shop Qualification Checklist (`CTP-01`–`CTP-06`, Unmanned Bench Only)

> **Honest Status Boundary:** Unmanned bench qualification runbook only (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Even a `6/6 PASS` bench run **never** authorizes live-animal operation.

## Pre-Run Sign-Off Header

- [ ] **Zero live dogs present** in test area (`zero_live_dogs_confirmed: true`)
- [ ] All Pre-Test Mechanical Safety Gates passed (`PPG-D05-01`..`PPG-D05-04`)
- **Operator ID:** `____________________` · **Date (UTC):** `____-__-__` · **Build Serial:** `____________`
- **Calibrated Instruments Used:** `____________________________________________________________`

## `CTP-01`–`CTP-06` Unmanned Bench Protocols (Synced to `bench_logs/d05_ctp_template.json`)

### [ ] CTP-01: Mechanical Weight-Latch Lockout Proof

- **Target Criteria:** Pedal resists 150 N foot force without rotating drum under 5 kg dummy deck load
- **Verified Components:** `WT_SPR`, `CAM_LCK`, `PEDAL1`
- **OpenSCAD Bench Rig Fixtures:** `occupancy_dummy_ballast_cradle`, `pedal_abuse_load_adapter`
- **Calibrated Instruments:** Calibrated 5.0 kg deadweight, 200 N crane scale / force gauge + pedal_abuse_load_adapter, digital angle gauge (<= 0.2 deg res)

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `ballast_mass_kg` (4-paw dummy occupancy trip ballast applied to slat deck) | `range` `[5.0, 6.0]` | `kg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `pedal_abuse_force_n` (Applied downward foot-pedal lockout abuse load) | `min` `150.0` | `N` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `drum_rotation_deg` (Measured rotary odor drum rotation under locked abuse load) | `max` `1.0` | `deg` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-02: Slat-Gap & Roller Shroud Pinch Proof

- **Target Criteria:** <= 3.5 mm slat gap gauge pass + zero exposed roller nip points
- **Verified Components:** `PAW_DRV`
- **OpenSCAD Bench Rig Fixtures:** `paw_pinch_go_nogo_gauge`
- **Calibrated Instruments:** Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `max_slat_gap_mm` (Maximum measured curved slat gap along walking deck) | `max` `3.5` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `nogo_4mm_probe_blocked` (4.0 mm paw-pinch no-go blade rejected across all gaps) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `exposed_nip_points_zero` (Zero exposed roller/flywheel nip points with shroud installed) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-03: Torsion-Spring Fail-Closed Seal Proof

- **Target Criteria:** Rotary drum returns flush against EPDM gasket in <= 0.5 s on pedal release
- **Verified Components:** `DRUM1`
- **OpenSCAD Bench Rig Fixtures:** `sto_drop_timer_mount`
- **Calibrated Instruments:** Optical/stopwatch timer (0.01 s res) on sto_drop_timer_mount, 0.1 mm feeler strip for EPDM perimeter gasket check

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `drum_return_time_s` (Torsion-spring rotary drum closure time after pedal release) | `max` `0.5` | `s` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `epdm_flush_seal_confirmed` (Rotary drum returns flush against EPDM perimeter seal) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-04: Manual Squeegee Washdown Containment Proof

- **Target Criteria:** Zero liquid leakage past sloped birch/stainless drip tray during 500 mL rinse test
- **Verified Components:** `DRUM1`, `CHAR1`
- **OpenSCAD Bench Rig Fixtures:** `thermal_and_splash_probe_bracket`
- **Calibrated Instruments:** 500 mL graduated cylinder + dyed water, dry blotting paper beneath birch/stainless drip tray perimeter

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `splash_test_volume_ml` (Manual rinse test volume poured over rear grate & squeegee tray) | `min` `500.0` | `mL` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `drip_tray_leakage_zero` (Zero liquid leakage past sloped birch/stainless drip tray) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-05: Passive Siphon & Charcoal Odor Seal Proof

- **Target Criteria:** Water-seal urine siphon holds airtight barrier and charcoal cartridge swaps tool-free
- **Verified Components:** `CHAR1`
- **OpenSCAD Bench Rig Fixtures:** `smoke_tracer_plenum_shroud`
- **Calibrated Instruments:** Millimeter depth ruler (1 mm res) for U-trap water seal head, manual charcoal cassette removal check

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `siphon_water_seal_mm` (Measured gravity urine U-trap water-seal head height) | `min` `30.0` | `mm` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `tool_free_charcoal_swap_ok` (0.9 kg passive charcoal cassette removes & reseats tool-free) | `bool_true` `True` | `bool` | `________` | `[ ] P / [ ] F` |

### [ ] CTP-06: Tip/Slide & Eddy-Brake Thermal Proof

- **Target Criteria:** Static 67.5 kg proof load (< 3 deg tilt) and eddy copper disc stays <= 45 C during 20 min spin
- **Verified Components:** `EDDY1`, `PAW_DRV`
- **OpenSCAD Bench Rig Fixtures:** `occupancy_dummy_ballast_cradle`, `thermal_and_splash_probe_bracket`
- **Calibrated Instruments:** Calibrated 67.5 kg deadweights, digital inclinometer (+/- 0.1 deg), K-type thermocouple meter (+/- 0.5 C), 20 min timer + spin driver

| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |
|---|---|---|---|---|---|
| `[ ]` | `static_proof_mass_kg` (Static 1.5x max-dog ballast deadweight on 4-paw cradle) | `min` `67.5` | `kg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `tilt_angle_deg` (Measured chassis tilt angle under static proof load) | `max` `2.99` | `deg` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `eddy_disc_peak_temp_c` (Peak C110 copper eddy-flywheel temperature during spin test) | `max` `45.0` | `C` | `________` | `[ ] P / [ ] F` |
| `[ ]` | `spin_duration_min` (Sustained continuous spin test duration under brisk trot drag) | `min` `20.0` | `min` | `________` | `[ ] P / [ ] F` |

## Deterministic Fail-Closed Grading Command

Copy the blank template, enter your measured bench values and instrument serials, and grade:

```bash
PYTHONPATH=src python3 -m dog_machines.bench_intake --template --machine d05 --out /tmp/d05_bench_run1.json
PYTHONPATH=src python3 -m dog_machines.bench_intake --grade /tmp/d05_bench_run1.json
# Exit codes: 0 = PASS (6/6), 2 = FAIL (>= 1 limit missed), 3 = INCOMPLETE (blank metrics remain)
```
