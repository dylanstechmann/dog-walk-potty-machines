# `CTP-01`–`CTP-06` Bench-Measurement Intake & Grading Guide (`D01`–`D05`, All 5 Residential Concepts)

> **Honest Status Boundary:** All tracked templates in `bench_logs/` are **blank (`hardware_status: unmeasured`)** because zero physical units have been fabricated or tested (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`). Even a `6/6 PASS` unmanned bench log **never** authorizes live-animal testing or unattended physical operation.

## CLI Usage (Zero-Dependency Stock Python)

```bash
# 1. Generate a blank CTP-01..CTP-06 bench log template for D02 or D05
PYTHONPATH=src python3 -m dog_machines.bench_intake --template --machine d02 --out /tmp/d02_run1.json

# 2. Fill run_metadata (operator_id, date_utc, serial_or_build_id, instrument_ids) and measured_value fields, then grade fail-closed
# Exit codes: 0 = PASS (6/6), 2 = FAIL (>= 1 limit missed), 3 = INCOMPLETE (blank metrics remain)
PYTHONPATH=src python3 -m dog_machines.bench_intake --grade /tmp/d02_run1.json

# 3. Verify tracked blank templates match safety-wiring.json & bench-prototype-pack.json thresholds
PYTHONPATH=src python3 -m dog_machines.bench_intake --check
```

> **Threshold Margin Note (`D02` `CTP-03`):** The bench qualification limit `sto_stopping_distance_mm <= 50.0 mm` provides `1.3×` safety headroom above the `37.1 mm` analytical wash-index stopping distance in `machines/d02/bench-prototype-pack.json` to absorb real relay/brake friction scatter while staying strictly below pinch reach.

## `D01` Qualification Thresholds ([`bench_logs/d01_ctp_template.json`](../bench_logs/d01_ctp_template.json))

| Test ID | Metric ID | Rule | Limit | Unit | Description |
|---|---|---|---|---|---|
| **CTP-01** | `sto_drop_time_ms` | `max` | `25.0` | `ms` | Hardware STO relay drop time (OCC1 -> KSAFE1) |
| **CTP-01** | `dom_act_residual_v` | `max` | `0.5` | `V` | Residual DOM-ACT rail voltage under forced MCU gate/wash command |
| **CTP-01** | `ballast_mass_kg` | `range` | `[5.0, 6.0]` | `kg` | 4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock |
| **CTP-01** | `corner_trip_sum_kg` | `max` | `4.5` | `kg` | Smallest weight that opens each deck switch from right above it, all 8 added up |
| **CTP-01** | `corner_trip_travel_mm` | `max` | `1.0` | `mm` | Furthest that a corner of the deck sinks before its switch opens |
| **CTP-01** | `every_corner_both_channels` | `bool_true` | `True` | `bool` | Each of the 8 corners, pressed on its own, opens both STO channels and closes them again |
| **CTP-01** | `restart_dwell_ms` | `min` | `1000.0` | `ms` | DOM-ACT rail off-time after the ballast lifts clear, every MCU command off |
| **CTP-01** | `rocking_ballast_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V while the ballast is rocked on and off the deck, every MCU command off |
| **CTP-01** | `stuck_command_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V for 10 s after the ballast lifts clear, MCU wash command held on |
| **CTP-01** | `kcmd_single_bypass_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V with MCU wash command held on when KCMD1 NC is jumpered shut alone, and again when KCMD2 NC is jumpered shut alone |
| **CTP-01** | `paired_status_fault_latches_off` | `bool_true` | `True` | `bool` | Breaking or shorting any one paired status wire to +24 V lights LED1 and holds every wash load off until power is cycled |
| **CTP-01** | `kcmd_edm_fault_latches_off` | `bool_true` | `True` | `bool` | Blocking or opening KCMD1:33-34 or KCMD2:33-34 NO EDM readback (or shorting it to +24 V) lights LED1 and latches every wash load off within 50 ms until power is cycled |
| **CTP-02** | `max_slat_gap_mm` | `max` | `3.5` | `mm` | Maximum measured curved slat gap along walking deck |
| **CTP-02** | `nogo_4mm_probe_blocked` | `bool_true` | `True` | `bool` | 4.0 mm paw-pinch no-go blade rejected across all gaps |
| **CTP-02** | `roller_apron_probe_blocked` | `bool_true` | `True` | `bool` | 12 mm roller-apron probe blocked at front/rear pinch points |
| **CTP-03** | `drum_return_time_s` | `max` | `0.5` | `s` | SPR_BRK torsion-spring rotary drum closure time on AC mains plug pull |
| **CTP-03** | `mag_brake_coast_stop_s` | `max` | `0.5` | `s` | Passive magnetic deck brake coast-to-zero time from 1.6 m/s spin |
| **CTP-03** | `unintended_coast_zero` | `bool_true` | `True` | `bool` | Zero unintended drum/gate motion or crush on mains loss |
| **CTP-03** | `rail_zero_until_reset` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V after the E-stop is released and after mains power returns, until RST1 is pressed and let go |
| **CTP-04** | `thermal_cutoff_trip_c` | `max` | `40.0` | `C` | Series mechanical bimetallic TFUSE1 cutoff trip temperature |
| **CTP-04** | `splash_test_volume_ml` | `min` | `500.0` | `mL` | Calibrated funnel saline splash volume poured over rear relief grate |
| **CTP-04** | `psu_bay_liquid_ingress_zero` | `bool_true` | `True` | `bool` | Zero moisture ingress detected in 24 V SELV PSU & STO bay |
| **CTP-05** | `inward_face_velocity_mps` | `min` | `0.25` | `m/s` | Anemometer inward capture draw across 6 rear relief slots (45 CFM) |
| **CTP-05** | `smoke_backflow_zero` | `bool_true` | `True` | `bool` | Zero visible smoke-tracer escape outside rear carbon plenum |
| **CTP-06** | `static_proof_mass_kg` | `min` | `67.5` | `kg` | Static 1.5x max-dog ballast deadweight on 4-paw cradle (67.5 kg) |
| **CTP-06** | `tilt_angle_deg` | `max` | `2.99` | `deg` | Measured chassis tilt angle under static proof + lateral push |
| **CTP-06** | `permanent_deformation_zero` | `bool_true` | `True` | `bool` | Zero permanent slat/rail/chassis deformation after unload |

## `D02` Qualification Thresholds ([`bench_logs/d02_ctp_template.json`](../bench_logs/d02_ctp_template.json))

| Test ID | Metric ID | Rule | Limit | Unit | Description |
|---|---|---|---|---|---|
| **CTP-01** | `sto_drop_time_ms` | `max` | `25.0` | `ms` | Hardware STO relay drop time (OCC1 -> KSAFE1) |
| **CTP-01** | `dom_act_residual_v` | `max` | `0.5` | `V` | Residual DOM-ACT rail voltage under forced MCU wash command |
| **CTP-01** | `ballast_mass_kg` | `range` | `[5.0, 6.0]` | `kg` | 4-paw dummy occupancy trip ballast in the middle of the belt |
| **CTP-01** | `corner_trip_sum_kg` | `max` | `4.5` | `kg` | Smallest weight that opens each deck switch from right above it, all 4 added up |
| **CTP-01** | `corner_trip_travel_mm` | `max` | `1.0` | `mm` | Furthest that a corner of the deck sinks before its switch opens |
| **CTP-01** | `every_corner_both_channels` | `bool_true` | `True` | `bool` | Each of the 4 corners, pressed on its own, opens both STO channels and closes them again |
| **CTP-01** | `restart_dwell_ms` | `min` | `1000.0` | `ms` | DOM-ACT rail off-time after the ballast lifts clear, every MCU command off |
| **CTP-01** | `rocking_ballast_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V while the ballast is rocked on and off the deck, every MCU command off |
| **CTP-01** | `stuck_command_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V for 10 s after the ballast lifts clear, MCU wash command held on |
| **CTP-01** | `kcmd_single_bypass_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V with MCU wash command held on when KCMD1 NC is jumpered shut alone, and again when KCMD2 NC is jumpered shut alone |
| **CTP-01** | `paired_status_fault_latches_off` | `bool_true` | `True` | `bool` | Breaking or shorting any one paired status wire to +24 V lights LED1 and holds every wash load off until power is cycled |
| **CTP-01** | `kcmd_edm_fault_latches_off` | `bool_true` | `True` | `bool` | Blocking or opening KCMD1:33-34 or KCMD2:33-34 NO EDM readback (or shorting it to +24 V) lights LED1 and latches every wash load off within 50 ms until power is cycled |
| **CTP-02** | `max_slat_gap_mm` | `max` | `3.0` | `mm` | Maximum measured drainage slat gap along belt |
| **CTP-02** | `nogo_4mm_probe_blocked` | `bool_true` | `True` | `bool` | 4.0 mm paw-pinch no-go blade rejected across all gaps |
| **CTP-02** | `roller_apron_probe_blocked` | `bool_true` | `True` | `bool` | 12 mm roller-apron probe blocked at front/rear pinch points |
| **CTP-03** | `sto_stopping_distance_mm` | `max` | `50.0` | `mm` | Belt travel after mains AC plug pull from 0.45 m/s wash index |
| **CTP-03** | `unintended_coast_zero` | `bool_true` | `True` | `bool` | Zero unintended crush/coast motion after power loss |
| **CTP-03** | `rail_zero_until_reset` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V after the E-stop is released and after mains power returns, until RST1 is pressed and let go |
| **CTP-03** | `walk_key_stopping_distance_mm` | `max` | `307.2` | `mm` | Belt travel after the walk key is pulled at 1.8 m/s, empty deck |
| **CTP-03** | `walk_key_wash_rail_zero` | `bool_true` | `True` | `bool` | Wash and scraper feeds stay at 0 V while the walk key is in, MCU wash command held on |
| **CTP-04** | `thermal_cutoff_trip_c` | `max` | `40.0` | `C` | Series mechanical bimetallic TFUSE1 cutoff trip temperature |
| **CTP-04** | `splash_test_volume_ml` | `min` | `500.0` | `mL` | Calibrated funnel saline splash volume poured over deck/curb |
| **CTP-04** | `psu_bay_liquid_ingress_zero` | `bool_true` | `True` | `bool` | Zero moisture ingress detected in 24 V SELV PSU & STO bay |
| **CTP-05** | `inward_face_velocity_mps` | `min` | `0.25` | `m/s` | Anemometer inward capture draw across baffled rear relief slots |
| **CTP-05** | `smoke_backflow_zero` | `bool_true` | `True` | `bool` | Zero visible smoke-tracer escape outside rear capture plenum |
| **CTP-06** | `static_proof_mass_kg` | `min` | `67.5` | `kg` | Static 1.5x max-dog ballast deadweight on 4-paw cradle |
| **CTP-06** | `tilt_angle_deg` | `max` | `2.99` | `deg` | Measured chassis tilt angle under static proof + lateral push |
| **CTP-06** | `permanent_deformation_zero` | `bool_true` | `True` | `bool` | Zero permanent slat/rail/chassis deformation after unload |

## `D03` Qualification Thresholds ([`bench_logs/d03_ctp_template.json`](../bench_logs/d03_ctp_template.json))

| Test ID | Metric ID | Rule | Limit | Unit | Description |
|---|---|---|---|---|---|
| **CTP-01** | `sto_drop_time_ms` | `max` | `25.0` | `ms` | Hardware STO relay drop time (OCC1 -> KSAFE1) |
| **CTP-01** | `dom_act_residual_v` | `max` | `0.5` | `V` | Residual DOM-ACT rail voltage under forced MCU wash/gate command |
| **CTP-01** | `ballast_mass_kg` | `range` | `[5.0, 6.0]` | `kg` | 4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock |
| **CTP-01** | `corner_trip_sum_kg` | `max` | `4.5` | `kg` | Smallest weight that opens each deck switch from right above it, all 8 added up |
| **CTP-01** | `corner_trip_travel_mm` | `max` | `1.0` | `mm` | Furthest that a corner of the deck sinks before its switch opens |
| **CTP-01** | `every_corner_both_channels` | `bool_true` | `True` | `bool` | Each of the 8 corners, pressed on its own, opens both STO channels and closes them again |
| **CTP-01** | `restart_dwell_ms` | `min` | `1000.0` | `ms` | DOM-ACT rail off-time after the ballast lifts clear, every MCU command off |
| **CTP-01** | `rocking_ballast_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V while the ballast is rocked on and off the deck, every MCU command off |
| **CTP-01** | `stuck_command_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V for 10 s after the ballast lifts clear, MCU wash command held on |
| **CTP-01** | `kcmd_single_bypass_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V with MCU wash command held on when KCMD1 NC is jumpered shut alone, and again when KCMD2 NC is jumpered shut alone |
| **CTP-01** | `paired_status_fault_latches_off` | `bool_true` | `True` | `bool` | Breaking or shorting any one paired status wire to +24 V lights LED1 and holds every wash load off until power is cycled |
| **CTP-01** | `kcmd_edm_fault_latches_off` | `bool_true` | `True` | `bool` | Blocking or opening KCMD1:33-34 or KCMD2:33-34 NO EDM readback (or shorting it to +24 V) lights LED1 and latches every wash load off within 50 ms until power is cycled |
| **CTP-02** | `max_slat_gap_mm` | `max` | `3.5` | `mm` | Maximum measured compact slat gap along walking deck |
| **CTP-02** | `nogo_4mm_probe_blocked` | `bool_true` | `True` | `bool` | 4.0 mm paw-pinch no-go blade rejected across all gaps |
| **CTP-02** | `roller_apron_probe_blocked` | `bool_true` | `True` | `bool` | 12 mm roller-apron probe blocked at front/rear pinch points |
| **CTP-03** | `stow_interlock_drop_ms` | `max` | `25.0` | `ms` | STOW1 positive-opening NC switch drop time on deck unlatch/lift |
| **CTP-03** | `damped_fold_rate_deg_s` | `max` | `45.0` | `deg/s` | Peak speed of the deck as the lift springs fold it |
| **CTP-03** | `unintended_drop_zero` | `bool_true` | `True` | `bool` | Zero uncontrolled deck drop or crush on unlatch / mains loss |
| **CTP-03** | `rail_zero_until_reset` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V after the E-stop is released and after mains power returns, until RST1 is pressed and let go |
| **CTP-04** | `thermal_cutoff_trip_c` | `max` | `40.0` | `C` | Series mechanical bimetallic TFUSE1 cutoff trip temperature |
| **CTP-04** | `splash_test_volume_ml` | `min` | `500.0` | `mL` | Calibrated funnel saline splash volume poured over relief grate |
| **CTP-04** | `psu_bay_liquid_ingress_zero` | `bool_true` | `True` | `bool` | Zero moisture ingress detected in upper wall-cabinet 24 V PSU bay |
| **CTP-05** | `inward_face_velocity_mps` | `min` | `0.25` | `m/s` | Anemometer inward capture draw across 6 compact relief slots (40 CFM) |
| **CTP-05** | `smoke_backflow_zero` | `bool_true` | `True` | `bool` | Zero visible smoke-tracer escape outside upper carbon scrubber tower |
| **CTP-06** | `static_proof_mass_kg` | `min` | `39.0` | `kg` | Static 1.5x max-dog ballast deadweight on compact deck (39.0 kg) |
| **CTP-06** | `tilt_angle_deg` | `max` | `2.99` | `deg` | Measured wall-mounted deck deflection/tilt under static proof load |
| **CTP-06** | `wall_cleat_slip_zero` | `bool_true` | `True` | `bool` | Zero French-cleat wall-stud slip or pullout after unload |

## `D04` Qualification Thresholds ([`bench_logs/d04_ctp_template.json`](../bench_logs/d04_ctp_template.json))

| Test ID | Metric ID | Rule | Limit | Unit | Description |
|---|---|---|---|---|---|
| **CTP-01** | `sto_drop_time_ms` | `max` | `25.0` | `ms` | Hardware STO relay drop time (OCC1 -> KSAFE1) |
| **CTP-01** | `dom_act_residual_v` | `max` | `0.5` | `V` | Residual DOM-ACT rail voltage under forced MCU wash/gate command |
| **CTP-01** | `ballast_mass_kg` | `range` | `[5.0, 6.0]` | `kg` | 4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock |
| **CTP-01** | `corner_trip_sum_kg` | `max` | `4.5` | `kg` | Smallest weight that opens each deck switch from right above it, all 8 added up |
| **CTP-01** | `corner_trip_travel_mm` | `max` | `1.0` | `mm` | Furthest that a corner of the deck sinks before its switch opens |
| **CTP-01** | `every_corner_both_channels` | `bool_true` | `True` | `bool` | Each of the 8 corners, pressed on its own, opens both STO channels and closes them again |
| **CTP-01** | `restart_dwell_ms` | `min` | `1000.0` | `ms` | DOM-ACT rail off-time after the ballast lifts clear, every MCU command off |
| **CTP-01** | `rocking_ballast_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V while the ballast is rocked on and off the deck, every MCU command off |
| **CTP-01** | `stuck_command_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V for 10 s after the ballast lifts clear, MCU wash command held on |
| **CTP-01** | `kcmd_single_bypass_rail_zero` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V with MCU wash command held on when KCMD1 NC is jumpered shut alone, and again when KCMD2 NC is jumpered shut alone |
| **CTP-01** | `paired_status_fault_latches_off` | `bool_true` | `True` | `bool` | Breaking or shorting any one paired status wire to +24 V lights LED1 and holds every wash load off until power is cycled |
| **CTP-01** | `kcmd_edm_fault_latches_off` | `bool_true` | `True` | `bool` | Blocking or opening KCMD1:33-34 or KCMD2:33-34 NO EDM readback (or shorting it to +24 V) lights LED1 and latches every wash load off within 50 ms until power is cycled |
| **CTP-02** | `max_slat_gap_mm` | `max` | `3.5` | `mm` | Maximum measured curved slat gap along booth walking deck |
| **CTP-02** | `nogo_4mm_probe_blocked` | `bool_true` | `True` | `bool` | 4.0 mm paw-pinch no-go blade rejected across all gaps |
| **CTP-02** | `roller_apron_probe_blocked` | `bool_true` | `True` | `bool` | 12 mm roller-apron probe blocked at front/rear pinch points |
| **CTP-03** | `louver_fail_open_s` | `max` | `0.4` | `s` | Rooftop LOUV1 spring damper fail-open time (10->85 deg) on AC mains plug pull |
| **CTP-03** | `drum_return_time_s` | `max` | `0.5` | `s` | Torsion-spring rotary odor drum closure time on AC mains plug pull |
| **CTP-03** | `unintended_coast_zero` | `bool_true` | `True` | `bool` | Zero unintended crush/coast motion and open portal clear on power loss |
| **CTP-03** | `rail_zero_until_reset` | `bool_true` | `True` | `bool` | DOM-ACT rail stays at 0 V after the E-stop is released and after mains power returns, until RST1 is pressed and let go |
| **CTP-04** | `thermal_cutoff_trip_c` | `max` | `40.0` | `C` | Series mechanical bimetallic TFUSE1 cutoff trip temperature |
| **CTP-04** | `splash_test_volume_ml` | `min` | `500.0` | `mL` | Calibrated funnel saline splash volume poured over booth grate & walls |
| **CTP-04** | `psu_bay_liquid_ingress_zero` | `bool_true` | `True` | `bool` | Zero moisture ingress detected in 24 V SELV PSU & STO bay |
| **CTP-05** | `inward_face_velocity_mps` | `min` | `0.25` | `m/s` | Anemometer inward capture draw across 6 booth relief slots (80 CFM HEPA+carbon) |
| **CTP-05** | `smoke_backflow_zero` | `bool_true` | `True` | `bool` | Zero visible smoke-tracer escape outside open walk-in portal at 80 CFM |
| **CTP-06** | `static_proof_mass_kg` | `min` | `72.0` | `kg` | Static 1.5x max-dog ballast deadweight on 4-paw cradle (72.0 kg) |
| **CTP-06** | `tilt_angle_deg` | `max` | `2.99` | `deg` | Measured booth plinth tilt angle with casters locked under static proof load |
| **CTP-06** | `permanent_deformation_zero` | `bool_true` | `True` | `bool` | Zero permanent slat/rail/arch deformation after unload |

## `D05` Qualification Thresholds ([`bench_logs/d05_ctp_template.json`](../bench_logs/d05_ctp_template.json))

| Test ID | Metric ID | Rule | Limit | Unit | Description |
|---|---|---|---|---|---|
| **CTP-01** | `ballast_mass_kg` | `range` | `[5.0, 6.0]` | `kg` | 4-paw dummy occupancy trip ballast applied to slat deck |
| **CTP-01** | `pedal_abuse_force_n` | `min` | `150.0` | `N` | Applied downward foot-pedal lockout abuse load |
| **CTP-01** | `drum_rotation_deg` | `max` | `1.0` | `deg` | Measured rotary odor drum rotation under locked abuse load |
| **CTP-02** | `max_slat_gap_mm` | `max` | `3.5` | `mm` | Maximum measured curved slat gap along walking deck |
| **CTP-02** | `nogo_4mm_probe_blocked` | `bool_true` | `True` | `bool` | 4.0 mm paw-pinch no-go blade rejected across all gaps |
| **CTP-02** | `exposed_nip_points_zero` | `bool_true` | `True` | `bool` | Zero exposed roller/flywheel nip points with shroud installed |
| **CTP-03** | `drum_return_time_s` | `max` | `0.5` | `s` | Torsion-spring rotary drum closure time after pedal release |
| **CTP-03** | `epdm_flush_seal_confirmed` | `bool_true` | `True` | `bool` | Rotary drum returns flush against EPDM perimeter seal |
| **CTP-04** | `splash_test_volume_ml` | `min` | `500.0` | `mL` | Manual rinse test volume poured over rear grate & squeegee tray |
| **CTP-04** | `drip_tray_leakage_zero` | `bool_true` | `True` | `bool` | Zero liquid leakage past sloped birch/stainless drip tray |
| **CTP-05** | `siphon_water_seal_mm` | `min` | `30.0` | `mm` | Measured gravity urine U-trap water-seal head height |
| **CTP-05** | `tool_free_charcoal_swap_ok` | `bool_true` | `True` | `bool` | 0.9 kg passive charcoal cassette removes & reseats tool-free |
| **CTP-06** | `static_proof_mass_kg` | `min` | `67.5` | `kg` | Static 1.5x max-dog ballast deadweight on 4-paw cradle |
| **CTP-06** | `tilt_angle_deg` | `max` | `2.99` | `deg` | Measured chassis tilt angle under static proof load |
| **CTP-06** | `eddy_disc_peak_temp_c` | `max` | `45.0` | `C` | Peak C110 copper eddy-flywheel temperature during spin test |
| **CTP-06** | `spin_duration_min` | `min` | `20.0` | `min` | Sustained continuous spin test duration under brisk trot drag |
