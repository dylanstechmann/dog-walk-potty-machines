# `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit (Zero Live Dogs)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `simulation_rehearsal_only: true`, `hardware_status: "unmeasured"`, `bench_measurements: []`). This agent-run preview covers D01–D05 and awaits owner review. No physical testing has taken place.

![CTP-01..06 OpenSCAD Test-Rig Kit](../renders/ctp_test_rig.png)

## 1. Kit CAD Summary

- **OpenSCAD Source:** [`cad/test_rig/ctp_test_rig.scad`](../cad/test_rig/ctp_test_rig.scad)
- **Multi-Node 3D Bundle:** [`godot/assets/models/ctp_test_rig.glb`](../godot/assets/models/ctp_test_rig.glb) (`6` single-body fixtures, `3394` triangles)
- **Portable Unloaded Kit Mass:** **`6.31 kg`** (modeled cradle limit of `67.5 kg` `CTP-06` static deadweight; splash funnel inner cone **`535.2 mL`**; shroud aperture **`220 × 220 mm`**)
- **Layout Audit:** Kit envelope `720.0 × 886.0 × 220.0 mm`, **`0`** floor clips (`|min_z| <= 1.0 mm`), **`0`** inter-fixture AABB overlaps, `1` connected solid per fixture

## 2. Six Modular Qualification Fixtures

| Part Name | Protocols | Process / Material | Size (`X × Y × Z` mm) | Est. Mass | Purpose |
|---|---|---|---|---:|---|
| `occupancy_dummy_ballast_cradle` | CTP-01, CTP-06 | CNC/bolted frame + rubber foot pads (`aluminum_6061_and_hdpe`) | `420 × 360 × 220` | 4.20 kg | Models the CTP-01 occupancy load and CTP-06 proof ballast up to 67.5 kg. Pad contact and capacity are unverified. |
| `paw_pinch_go_nogo_gauge` | CTP-02 | FDM 3D print (0.2 mm layers, 4 perimeters) (`petg_fdm`) | `210 × 80 × 22` | 0.14 kg | Compares slat openings with three 18 mm wide blade tips. The integral 12 mm rod and blades remain physically unverified. |
| `sto_drop_timer_mount` | CTP-01, CTP-03 | FDM 3D print + M5 split-ear through-bolt + 4 mm D02 shim (`petg_fdm`) | `146 × 110 × 95` | 0.22 kg | Clamps onto D05 (32 mm) or D02 (28 mm with 4 mm shim) stanchions via twin M5 split ears to time <= 25 ms STO drop and <= 0.5 s drum spring closure. |
| `pedal_abuse_load_adapter` | CTP-01 | 100%-infill PETG-CF (~0.45 kg) or CNC 6061-T6 (~0.95 kg) (`petg_cf_or_6061`) | `160 × 64 × 76` | 0.45 kg | Slim 64 mm U-saddle engaging D05's 34x34x14 mm foot treadle (with overhead Z=34 mm locking pin) and crane-scale eye for 150 N lockout proof (requires outboard pedal clearance). |
| `thermal_and_splash_probe_bracket` | CTP-04, CTP-06 | FDM 3D print + slotted Ø6.5 mm K-type thermocouple clip (`petg_and_silicone`) | `230 × 170 × 178` | 0.52 kg | Holds slotted K-type thermocouple clip and >= 500 mL (535 mL cone) calibrated splash funnel for D02 <= 40 C rinse/PSU splash and D05 <= 45 C eddy-disc tests. |
| `smoke_tracer_plenum_shroud` | CTP-05 | FDM 3D print + EPDM base seal + D05 reducer gasket collar (`petg_fdm`) | `256 × 256 × 170` | 0.78 kg | 220x220 mm inner opening clears D02's Ø188 mm carbon port & rear relief slots (uses removable EPDM reducer gasket on D05's 120 mm charcoal chimney) with Ø72 mm anemometer collar. |

## 3. Residential cradle preview

Press **T** in Godot and choose D01–D05. **Kit** shows the six loose fixtures. Use the slider or **[** and **]** to move the empty cradle in 1% steps. **Rear**, **Center** and **Front** jump to 10%, 50% and 90% of the available travel. D03 uses the deployed deck. D06 has no residential intake template.

### Footprint and proof ballast

The footprint screen requires at least 200 mm of spare length and 50 mm of spare width across the entire profile envelope. These are total differences. The slat span below is shorter.

CTP-06 compares the [intake target](BENCH_MEASUREMENT_INTAKE.md) with the modeled ballast limit of 67.5 kg. Both numbers describe deadweights. The estimated empty cradle mass is separate and gives no extra capacity. A zero margin means the target exactly equals the limit. No load or pad contact is verified.

| Machine | Profile L × W (mm) | Spare L × W (mm) | Footprint | Timer clamp | CTP-06 target | Margin |
|---|---:|---:|---|---|---:|---:|
| D01 | 1320 × 560 | 900 × 200 | Within limits | 30/28 mm (2/4 mm shim, end-thread) | 67.5 kg | +0.0 kg |
| D02 | 1190 × 560 | 770 × 200 | Within limits | 28 mm + 4 mm shim (end-thread) | 67.5 kg | +0.0 kg |
| D03 | 1000 × 480 | 580 × 120 | Within limits | **Blocked (92 < 95 mm span)** | 39.0 kg | +28.5 kg |
| D04 | 1340 × 580 | 920 × 220 | Within limits | **Blocked (38 mm wall, no post)** | 72.0 kg | **Blocked (-4.5 kg)** |
| D05 | 1280 × 540 | 860 × 180 | Within limits | 32 mm direct (end-thread) | 67.5 kg | +0.0 kg |

### Level cradle above the slats

The preview keeps the 420 × 360 mm footprint inside the upper slat span. The level cradle base is set by the highest slat with positive area beneath any pad. A gap is the distance from that plane to the highest material beneath the indicated pair. The side view exaggerates height. A zero gap can coincide with substantial openings.

| Machine | Upper slat span | Rear pose gap | Center pose gap | Front pose gap |
|---|---:|---:|---:|---:|
| D01 | 752.5 mm | 0.06 mm | 2.93 mm | 13.52 mm |
| D02 | 1099.0 mm | 0.00 mm | 0.00 mm | 0.00 mm |
| D03 | 584.5 mm | 2.18 mm | 4.11 mm | 9.76 mm |
| D04 | 752.5 mm | 0.05 mm | 2.56 mm | 11.85 mm |
| D05 | 752.5 mm | 0.08 mm | 3.93 mm | 18.06 mm |

### Four pad footprints

Each 60 mm pad has 24 sides in the OpenSCAD model and covers 2,795.25 mm² in plan view. The maps split each footprint into slat tops at the cradle plane (teal), slat tops below it (amber) and openings (gray). Openings include both slat gaps and drainage slots.

The table gives the percentage of the four footprints combined that lies over material at the cradle plane. The range covers 101 evenly spaced positions, including both ends. Values can jump when a pad first overlaps a higher slat. No interpolation or load rating is implied.

| Machine | Rear | Center | Front | Sampled range |
|---|---:|---:|---:|---:|
| D01 | 28.46% | 35.36% | 2.06% | 0.02–92.09% |
| D02 | 52.74% | 53.66% | 52.74% | 52.68–54.30% |
| D03 | 11.06% | 35.36% | 16.62% | 0.06–36.35% |
| D04 | 28.46% | 35.36% | 2.06% | 0.02–92.09% |
| D05 | 28.46% | 35.36% | 2.06% | 0.02–92.09% |

On D02 at center, both gaps are zero. The material at the plane covers 53.66% of the footprints and the remaining 46.34% lies over openings. These are geometric projections of the empty kit. They omit tilt, compression, pressure, load sharing, stability and interference with other parts. D04’s proof load remains blocked.

The [rig summary](../machines/ctp-test-rig-summary.json) records the four pad areas at each preset and the combined percentage at every slider position.

### CTP-02 opening comparison

Choose **CTP-02** or **Gap gauge** to expose the deployed deck. Select **Gaps** or **Slots**, then click the map or step with `[` and `]`. Switch blades to compare the centered tip outlines. The deck marker locates the opening. The enlarged plan shows the blade at the same scale as the opening.

| Deck | Slat gaps | Widest gap | Intake limit | Above limit | Largest height step | Internal slots |
|---|---:|---:|---:|---:|---:|---:|
| D01 | 17 | 3.5 mm | 3.5 mm | 0 | 3.370 mm | 0 |
| D02 | 28 | 3.0 mm | 3.0 mm | 0 | 0.000 mm | 87 |
| D03 | 13 | 3.5 mm | 3.5 mm | 0 | 3.130 mm | 0 |
| D04 | 17 | 3.5 mm | 3.5 mm | 0 | 2.958 mm | 0 |
| D05 | 17 | 3.5 mm | 3.5 mm | 0 | 4.494 mm | 0 |

The intake limit applies to the horizontal gap between successive upper slats. The height step is the absolute difference between their top elevations. Slots are enclosed openings within a single slat and are counted separately.

Each count below compares a blade tip to an opening in plan. **Clear** leaves space on both axes. **Touch** means an exact nominal match on at least one axis with no overlap. **Overlap** means the tip extends over material. Equality leaves no allowance for tolerances.

| Opening type | Blade tip | Clear | Touch | Overlap |
|---|---|---:|---:|---:|
| Gaps | 3.0 × 18 mm | 64 | 28 | 0 |
| Gaps | 3.5 × 18 mm | 0 | 64 | 28 |
| Gaps | 4.0 × 18 mm | 0 | 0 | 92 |
| Slots | 3.0 × 18 mm | 87 | 0 | 0 |
| Slots | 3.5 × 18 mm | 87 | 0 | 0 |
| Slots | 4.0 × 18 mm | 87 | 0 | 0 |

**D02 review.** The 4 mm blade outline has space on both axes in 87 drainage slots. Review these separately from the 28 inter-slat gaps when interpreting the 4 mm probe requirement.

This stationary top view omits insertion depth, the rest of the gauge, deck ends, rollers, guards, deformation and motion. Probe access and rejection remain unverified. The preview writes no bench measurements.

### Stepped gauge approach

Choose **Center tip** to align the selected blade with the middle of the opening. **Center row** aligns the middle blade along the length of the opening while keeping the selected blade centered across its width. **Plan** returns to the single-tip comparison.

The three blades project 46, 40 and 34 mm from one shoulder. Their centers are 46 mm apart. Moving the slider lowers the rigid gauge from 24 mm above the reference plane to the first touch by any blade, including edge contact, or until the selected tip reaches that plane. The reference is the higher adjacent slat top for a gap, or the surrounding slat top for a slot.

The counts below cover the five deployed decks. The last column counts modeled touches before the selected blade reaches the plane.

| Alignment | Selected blade | Plane reached without contact | Touch at plane | Earlier touch |
|---|---:|---:|---:|---:|
| Center tip | 3.0 mm | 151 | 28 | 0 |
| Center tip | 3.5 mm | 87 | 0 | 92 |
| Center tip | 4.0 mm | 0 | 0 | 179 |
| Center row | 3.0 mm | 151 | 28 | 0 |
| Center row | 3.5 mm | 87 | 0 | 92 |
| Center row | 4.0 mm | 87 | 0 | 92 |

On D02, compare the 4 mm blade at the same drainage slot in both alignments. With the tip centered, the longer 3 mm blade touches the slat while the selected tip is 12 mm above it. Centering the row moves the blades sideways by 46 mm and allows the selected tip to reach the plane without a modeled touch.

Only tip encounters with upper slat faces count. The approach stops at the plane even when there is room below. The preview excludes other components, insertion depth, tilt, compliance and manufacturing tolerances. Physical blade rejection remains unmeasured.

### D02 slot depth

With D02 and **Slots** selected, choose **Slot depth**. This starts with the blade row centered when opened from **Plan**. Switch alignment or blade, pick a slot on the map and drag **Lower gauge**. The cutaway exposes the modeled belt and frame under the tips.

The selected tip stops at the 14.0 mm slat underside or the first touch of any tip with the belt or frame. Depth is positive downward from the slat top. A negative value means that the selected tip is still above it. Slot numbers run rear to front, with three lanes per slat in order of increasing CAD Y.

The table compares all three blade selections with the row centered. The last column gives the first surface touched for the 4 mm selection.

| Slot numbers | 3 mm depth | 3.5 mm depth | 4 mm depth | 4 mm selection |
|---|---:|---:|---:|---|
| 1–3 | 14.000 mm | 11.927 mm | 6.253 mm | Belt roller |
| 4–6, 82–84 | 14.000 mm | 12.000 mm | 6.000 mm | Frame crossbar |
| 7–81 | 14.000 mm | 14.000 mm | 14.000 mm | Underside reached |
| 85–87 | 14.000 mm | 11.386 mm | 5.194 mm | Belt roller |

The longer 3 mm blade reaches lower features first when the 4 mm blade is selected. Centering the tip instead of the row makes the longer blade meet the slat top with the selected tip still 12 mm above it. The [rig summary](../machines/ctp-test-rig-summary.json) records both alignments for every slot. Decimal places reflect model coordinates.

This comparison covers rigid blade tips on a stationary deck. It omits the handle, other assemblies, motion, tilt, deflection and tolerances. Reaching the underside establishes no physical clearance or probe result. Bench measurements remain blank.

### D02 guard check

Choose **Guard check** on a D02 slot. **Find overlap** selects an affected placement. Use **Flip rod** to turn the whole gauge 180° about the deck normal while keeping the same slot and alignment. The gauge stays at the start of the approach, with the selected blade 24 mm above the slat. Red marks an intersection in that pose.

The 12 mm rod extends 62 mm beyond the handle. The side guard and frame sections are constant from Z = 291 to 353 mm throughout the sampled X range. That band covers the rod from the start of the approach down to the selected tip’s underside limit. A side overlap is already present at the start.

The table lists every setting with an overlap. A slot can intersect both parts.

| Rod points toward | Alignment | Blade | Guard overlap count | Slot numbers with post overlap |
|---|---|---:|---:|---|
| +Y | Center tip | 3 mm | 29 | 27 |
| −Y | Center tip | 3 mm | 28 | 22 |

The [rig summary](../machines/ctp-test-rig-summary.json) covers 1,044 placements. Slot 85 is just beyond the front edge of the guard with the 3 mm tip centered and the rod pointing toward −Y. Turning the gauge also moves its flat back across the slot.

This checks the integral rod against the stationary side guards and frame only. It excludes the grip, hand access and motion between poses. The slot depth view uses the original +Y orientation. The CTP-02 roller-apron probe result remains unmeasured.

### Deck-end roller-apron probe zones (D01–D05)

Choose **CTP-02** (or **Gap gauge**) and press **Aprons** to inspect the rear and front deck ends along the Y = 0 centerline against the integral Ø12 mm gauge rod. All measurements come directly from the stationary `belt`, `frame`, and `wash_bar` GLB meshes.

| Machine | End | Exposed roller | Nearest structure | Slat-to-structure gap | Roller-to-structure | Solid overlap | Ø12 mm probe |
|---|---|---:|---|---:|---:|---:|---|
| D01 | Rear | 48.75 mm | Exit paw-rinse grate lip | 77.75 mm | +29.00 mm | 0.0 mm | Admitted (open top) |
| D01 | Front | 48.75 mm | Front entry ramp | 78.75 mm | +30.00 mm | 0.0 mm | Admitted (open top) |
| D02 | Rear | 45.50 mm | Carbon plenum housing | 55.50 mm | +10.00 mm | 0.0 mm | Admitted (open top) |
| D02 | Front | 45.50 mm | Front anti-pinch roller apron | 39.50 mm | -6.00 mm | **6.0 mm** | Admitted (open top) |
| D03 | Rear | 47.75 mm | Stationary rear relief grate | 107.75 mm | +60.00 mm | 0.0 mm | Admitted (open top) |
| D03 | Front | 47.75 mm | Front fold-deck crossbar bumper | 51.75 mm | +4.00 mm | 0.0 mm | Admitted (open top) |
| D04 | Rear | 53.75 mm | Stationary rear relief grate | 103.75 mm | +50.00 mm | 0.0 mm | Admitted (open top) |
| D04 | Front | 53.75 mm | Front step-in threshold ramp | 121.75 mm | +68.00 mm | 0.0 mm | Admitted (open top) |
| D05 | Rear | 43.75 mm | Stationary rear relief grate | 123.75 mm | +80.00 mm | 0.0 mm | Admitted (open top) |
| D05 | Front | 43.75 mm | None (open deck end; no front apron) | Open end | Open end | 0.0 mm | Admitted (open top) |

**D02 front overlap.** The `d02_frame` front anti-pinch roller apron (X = 654..690 mm) intersects the front Ø72 mm belt roller (X = 588..660 mm) by **6.0 mm** while leaving a 39.5 mm top opening above the exposed roller. On D05, the front deck end has no roller apron at deck height. Physical roller-apron probe rejection remains unmeasured.

### Stationary rear relief grates (D01, D03, D04, D05)

On D01, D03, D04, and D05, press **Grate** inside **CTP-02** to inspect the stationary rear `potty_relief_grate` openings, closed `potty_gate` rotary drum clearances, and 3D-vs-DXF slot deltas. (D02 uses a continuous perforated drainage belt and has no stationary rear grate.)

| Machine | 3D slot (X × Y mm) | DXF nominal (X × Y mm) | Δ width / span | Drum core clearance | Drum flange clearance | Plenum overlap |
|---|---:|---:|---:|---:|---:|---:|
| D01 | 6 × 27.627 × 512 | 6 × 24.0 × 484 | +3.627 / +28 mm | 33.316 mm | 20.197 mm | **5.0 mm** |
| D03 | 6 × 16.427 × 428 | 6 × 16.0 × 412 | +0.427 / +16 mm | 16.152 mm | 4.175 mm | 0.0 mm |
| D04 | 6 × 27.627 × 530 | 6 × 24.0 × 502 | +3.627 / +28 mm | 33.316 mm | 20.197 mm | 0.0 mm |
| D05 | 6 × 25.760 × 490 | 6 × 24.0 × 470 | +1.760 / +20 mm | 24.734 mm | 12.186 mm | 0.0 mm |

All 24 modeled relief-grate slots across D01, D03, D04, and D05 admit both the 4.0 mm no-go blade and the Ø12.0 mm probe rod by design (waste-drop zone separate from the walking slat deck). Modeled grates are 12.0 mm thick in 3D versus 3.0 mm 304 stainless DXF plates, and D01's `carbon_plenum_housing` intrudes 5.0 mm into the rear edge of the grate at X = −620..−615 mm.

### Remaining CTP fixture fits (timer clamp, pedal adapter & plenum shroud)

Select **Timer clamp**, **Pedal adapter**, or **Tracer shroud** (or **CTP-05**) on any residential deck in Godot to view the 2D fixture-fit cross-section derived from `ctp_test_rig.glb` and the host GLB.

| Machine | `sto_drop_timer_mount` (32 mm jaw / 95 mm tall / 8 mm throat) | `pedal_abuse_load_adapter` (64 mm saddle / 12 mm walls) | `smoke_tracer_plenum_shroud` (220 mm aperture / 256 mm flange) |
|---|---|---|---|
| D01 | Front 30.0 mm stanchion needs a 2.0 mm shim (kit only lists a 4.0 mm D02 shim); rear 28.0 mm post matches the 4.0 mm shim only with the rear splash guard removed; 8.0 mm throat requires end-threading before upper rail assembly. | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Ø180 mm port fits inside the 220 mm shroud aperture (+40 mm), but the rear polycarbonate splash guard (X = -690..-680 mm) slices 170 mm vertically through the carbon plenum housing in CAD. |
| D02 | Front 28.0 mm stanchion fits with the 4.0 mm shim and clears the splash guard by 41.0 mm (mid and rear posts intersect the splash panels); 8.0 mm throat still requires end-threading before top rail. | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Ø188 mm port fits inside the 220 mm aperture (+32 mm), but the solid rear bulkhead (Z <= 376 mm) covers the -X blower port and the rear splash guard slices 160 mm through the carbon plenum housing. |
| D03 | No upper stanchions; both rear 28.0 mm dock legs and front 32.0 mm folding legs have only 92.0 mm clear span vs the 95.0 mm collar height (-3.0 mm shortfall), plus 8.0 mm jaw throat. | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Ø204 mm cabinet intake clears the 220 mm aperture (+16 mm) on a 330 × 310 mm face with zero splash-guard interference. |
| D04 | Acoustic arch shell has 38.0 mm walls (exceeds 32.0 mm jaw by 6.0 mm) and no square stanchions; clamp cannot mount. | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Rooftop Ø224 mm exhaust port exceeds the 220 mm shroud aperture by 4 mm (-4 mm) and shares the turret with LOUV1 fail-open louver. |
| D05 | Front 32.0 mm stanchion fits directly (zero shim) clear of the rear splash guard (mid 32.0 mm post intersects the rear splash guard in CAD); 8.0 mm throat requires end-threading before upper crossbar assembly. | Only 3.0 mm separates the treadle from the -Y birch cheek vs the 12.0 mm U-saddle wall (9.0 mm flush / 17.0 mm centered cheek overlap), and the crank arm enters through the solid -X saddle wall and locking-pin band. | Only 8.0 mm separates the rear frame wall from the chimney -X port (vs 170 mm shroud depth); top mounting overhangs the 120 mm chimney by 136 mm total, and the rear splash guard slices 295 mm through the chimney. |

These checks evaluate static CAD solids only; fixture tolerance stacks, hand access, and physical bench readings remain unmeasured (`hardware_status: "unmeasured"`, `bench_measurements: []`).

## 4. Protocol assignments

Select a protocol in Godot to inspect its targets and assigned fixtures. All hardware remains unmeasured. A fixture assignment describes the intended comparison only.

### [D01 checklist](D01_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 45 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (wide_rubber_leveling_feet_and_rear_wall_tether) |

### [D02 checklist](D02_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.0 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 55 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (antislip_leveling_feet_and_rear_wall_antitip_brackets) |

### [D03 checklist](D03_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 40 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (39.0 kg) with < 3 deg tilt (wall_stud_french_cleat_rails_with_damped_gas_struts) |

### [D04 checklist](D04_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 80 CFM target |
| CTP-06 | **CTP-06 blocked with this kit. The 72.0 kg target exceeds the 67.5 kg cradle limit by 4.5 kg.** | Static 1.5x max dog load (72.0 kg) with < 3 deg tilt (heavy_gravity_base_with_lockable_transport_casters) |

### [D05 checklist](D05_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, D05 Foot-Pedal 150 N Lockout Load Adapter | Pedal resists 150 N foot force without rotating drum under 5 kg dummy deck load |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + zero exposed roller nip points |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Rotary drum returns flush against EPDM gasket in <= 0.5 s on pedal release |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Zero liquid leakage past sloped birch/stainless drip tray during 500 mL rinse test |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Water-seal urine siphon holds airtight barrier and charcoal cartridge swaps tool-free |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle, Thermal Probe & 500 mL Splash Funnel Stand | Static 67.5 kg proof load (< 3 deg tilt) and eddy copper disc stays <= 45 C during 20 min spin |

## 5. Verification & Rebuild Commands

```bash
PYTHONPATH=src python3 -m dog_machines.test_rig --build
PYTHONPATH=src python3 -m dog_machines.build_manual --build
PYTHONPATH=src python3 -m dog_machines.home_fit
PYTHONPATH=src python3 -m dog_machines.test_rig --check
PYTHONPATH=src python3 -m unittest discover -s tests/cad -p test_ctp_test_rig.py -v
```
