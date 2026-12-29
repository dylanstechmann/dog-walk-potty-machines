# `CTP-01`–`CTP-06` Bench Qualification Test-Rig Kit (Zero Live Dogs)

> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `simulation_rehearsal_only: true`, `hardware_status: "unmeasured"`, `bench_measurements: []`). This agent-run preview covers D01–D05 and awaits owner review. No physical testing has taken place.

![CTP-01..06 OpenSCAD Test-Rig Kit](../renders/ctp_test_rig.png)

## 1. Kit CAD Summary

- **OpenSCAD Source:** [`cad/test_rig/ctp_test_rig.scad`](../cad/test_rig/ctp_test_rig.scad)
- **Multi-Node 3D Bundle:** [`godot/assets/models/ctp_test_rig.glb`](../godot/assets/models/ctp_test_rig.glb) (`6` single-body fixtures, `3588` triangles)
- **Portable Unloaded Kit Mass:** **`6.96 kg`** (modeled cradle limit of `75.0 kg` `CTP-06` static deadweight; splash funnel inner cone **`535.2 mL`**; shroud aperture **`236 × 236 mm`**)
- **Layout Audit:** Kit envelope `720.0 × 890.0 × 250.0 mm`, **`0`** floor clips (`|min_z| <= 1.0 mm`), **`0`** inter-fixture AABB overlaps, `1` connected solid per fixture

## 2. Six Modular Qualification Fixtures

| Part Name | Protocols | Process / Material | Size (`X × Y × Z` mm) | Est. Mass | Purpose |
|---|---|---|---|---:|---|
| `occupancy_dummy_ballast_cradle` | CTP-01, CTP-06 | CNC/bolted cruciform-rib frame + rubber foot pads (`aluminum_6061_and_hdpe`) | `420 × 360 × 250` | 4.80 kg | Models the CTP-01 occupancy load and CTP-06 proof ballast up to 75.0 kg across D01-D05 (including D04's 72.0 kg target with +3.0 kg margin). Pad contact and capacity are unverified. |
| `paw_pinch_go_nogo_gauge` | CTP-02 | FDM 3D print (0.2 mm layers, 4 perimeters) (`petg_fdm`) | `210 × 80 × 22` | 0.14 kg | Compares slat openings with three 18 mm wide blade tips. The integral 12 mm rod and blades remain physically unverified. |
| `sto_drop_timer_mount` | CTP-01, CTP-03 | FDM 3D print + M5 captive-bolt ears + side pinch screws + snap shim set (`petg_fdm`) | `152 × 114 × 76` | 0.24 kg | Compact 76 mm-tall, 40 mm open-throat side-entry C-clamp fitting D01-D05 stanchions (28-32 mm), D03 92 mm legs, and D04 38 mm front portal walls with zero end-threading. |
| `pedal_abuse_load_adapter` | CTP-01 | 100%-infill PETG-CF (~0.42 kg) or CNC 6061-T6 (~0.88 kg) (`petg_cf_or_6061`) | `152 × 44 × 76` | 0.42 kg | Slim 44 mm open-front U-cradle (8 mm walls, 28 mm pocket, raised Z=44 mm Ø10 mm locking pin) clearing D05's -Y birch cheek (11.0 mm gap) and crank arm for 150 N lockout proof. |
| `thermal_and_splash_probe_bracket` | CTP-04, CTP-06 | FDM 3D print + slotted Ø6.5 mm K-type thermocouple clip (`petg_and_silicone`) | `230 × 170 × 178` | 0.52 kg | Holds slotted K-type thermocouple clip and >= 500 mL (535 mL cone) calibrated splash funnel for D02 <= 40 C rinse/PSU splash and D05 <= 45 C eddy-disc tests. |
| `smoke_tracer_plenum_shroud` | CTP-05 | FDM 3D print + EPDM base seal + D05 reducer gasket collar (`petg_fdm`) | `260 × 260 × 170` | 0.84 kg | 236x236 mm inner opening on a 260x260 mm flange clears D01-D05 ports (including D04 Ø224 mm turret and D05 flush -X chimney face) with zero flange overhang and Ø72 mm anemometer collar. |

## 3. Residential cradle preview

Press **T** in Godot and choose D01–D05. **Kit** shows the six loose fixtures. Use the slider or **[** and **]** to move the empty cradle in 1% steps. **Rear**, **Center** and **Front** jump to 10%, 50% and 90% of the available travel. D03 uses the deployed deck. D06 has no residential intake template.

### Footprint and proof ballast

The footprint screen requires at least 200 mm of spare length and 50 mm of spare width across the entire profile envelope. These are total differences. The slat span below is shorter.

CTP-06 compares the [intake target](BENCH_MEASUREMENT_INTAKE.md) with the modeled ballast limit of 75.0 kg. Both numbers describe deadweights. The estimated empty cradle mass is separate and gives no extra capacity. A zero margin means the target exactly equals the limit. No load or pad contact is verified.

| Machine | Profile L × W (mm) | Spare L × W (mm) | Footprint | Timer clamp | CTP-06 target | Margin |
|---|---:|---:|---|---|---:|---:|
| D01 | 1320 × 560 | 900 × 200 | Within limits | 30 mm (10 mm shim, side-entry) | 67.5 kg | +7.5 kg |
| D02 | 1190 × 560 | 770 × 200 | Within limits | 28 mm (12 mm shim, side-entry) | 67.5 kg | +7.5 kg |
| D03 | 1000 × 480 | 580 × 120 | Within limits | 28 mm (12 mm shim, side-entry) | 39.0 kg | +36.0 kg |
| D04 | 1340 × 580 | 920 × 220 | Within limits | 38 mm (2 mm shim, side-entry) | 72.0 kg | +3.0 kg |
| D05 | 1280 × 540 | 860 × 180 | Within limits | 32 mm (8 mm shim, side-entry) | 67.5 kg | +7.5 kg |

### Level cradle above the slats

The preview keeps the 420 × 360 mm footprint inside the upper slat span. The level cradle base is set by the highest slat with positive area beneath any pad. A gap is the distance from that plane to the highest material beneath the indicated pair. The side view exaggerates height. A zero gap can coincide with substantial openings.

| Machine | Upper slat span | Rear pose gap | Center pose gap | Front pose gap |
|---|---:|---:|---:|---:|
| D01 | 752.5 mm | 0.06 mm | 3.02 mm | 13.89 mm |
| D02 | 1099.0 mm | 0.00 mm | 0.00 mm | 0.00 mm |
| D03 | 530.3 mm | 4.25 mm | 6.86 mm | 10.09 mm |
| D04 | 752.5 mm | 0.05 mm | 2.56 mm | 11.85 mm |
| D05 | 752.5 mm | 0.08 mm | 3.93 mm | 18.06 mm |

### Four pad footprints

Each 60 mm pad has 24 sides in the OpenSCAD model and covers 2,795.25 mm² in plan view. The maps split each footprint into slat tops at the cradle plane (teal), slat tops below it (amber) and openings (gray). Openings include both slat gaps and drainage slots.

The table gives the percentage of the four footprints combined that lies over material at the cradle plane. The range covers 101 evenly spaced positions, including both ends. Values can jump when a pad first overlaps a higher slat. No interpolation or load rating is implied.

| Machine | Rear | Center | Front | Sampled range |
|---|---:|---:|---:|---:|
| D01 | 28.46% | 35.36% | 2.06% | 0.02–92.09% |
| D02 | 52.74% | 53.66% | 52.74% | 52.68–54.30% |
| D03 | 6.97% | 12.50% | 18.61% | 0.01–32.46% |
| D04 | 28.46% | 35.36% | 2.06% | 0.02–92.09% |
| D05 | 28.46% | 35.36% | 2.06% | 0.02–92.09% |

On D02 at center, both gaps are zero. The material at the plane covers 53.66% of the footprints and the remaining 46.34% lies over openings. These are geometric projections of the empty kit. They omit tilt, compression, pressure, load sharing, stability and interference with other parts. D04’s 72.0 kg proof target clears the upgraded 75.0 kg cradle limit with +3.0 kg margin.

The [rig summary](../machines/ctp-test-rig-summary.json) records the four pad areas at each preset and the combined percentage at every slider position.

### CTP-02 opening comparison

Choose **CTP-02** or **Gap gauge** to expose the deployed deck. Select **Gaps** or **Slots**, then click the map or step with `[` and `]`. Switch blades to compare the centered tip outlines. The deck marker locates the opening. The enlarged plan shows the blade at the same scale as the opening.

| Deck | Slat gaps | Widest gap | Intake limit | Above limit | Largest height step | Internal slots |
|---|---:|---:|---:|---:|---:|---:|
| D01 | 17 | 3.5 mm | 3.5 mm | 0 | 3.457 mm | 0 |
| D02 | 28 | 3.0 mm | 3.0 mm | 0 | 0.000 mm | 87 |
| D03 | 13 | 3.1 mm | 3.5 mm | 0 | 3.228 mm | 0 |
| D04 | 17 | 3.5 mm | 3.5 mm | 0 | 2.958 mm | 0 |
| D05 | 17 | 3.5 mm | 3.5 mm | 0 | 4.494 mm | 0 |

The intake limit applies to the horizontal gap between successive upper slats. The height step is the absolute difference between their top elevations. Slots are enclosed openings within a single slat and are counted separately.

Each count below compares a blade tip to an opening in plan. **Clear** leaves space on both axes. **Touch** means an exact nominal match on at least one axis with no overlap. **Overlap** means the tip extends over material. Equality leaves no allowance for tolerances.

| Opening type | Blade tip | Clear | Touch | Overlap |
|---|---|---:|---:|---:|
| Gaps | 3.0 × 18 mm | 64 | 28 | 0 |
| Gaps | 3.5 × 18 mm | 0 | 51 | 41 |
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

| Machine | End | Exposed roller | Nearest structure | Entry opening | Roller / slat-corner clr | Solid overlap | Ø12 mm probe |
|---|---|---:|---|---:|---:|---:|---|
| D01 | Rear | 43.75 mm | Rear above-slat anti-pinch roller apron hood | 6.00 mm | +13.00 / +1.71 mm | 0.0 mm | Blocked |
| D01 | Front | 43.75 mm | Front above-slat anti-pinch roller apron hood | 4.61 mm | +13.50 / +2.21 mm | 0.0 mm | Blocked |
| D02 | Rear | 45.50 mm | Rear above-slat anti-pinch roller apron hood | 5.50 mm | +12.50 / +2.08 mm | 0.0 mm | Blocked |
| D02 | Front | 45.50 mm | Front above-slat anti-pinch roller apron hood | 5.50 mm | +12.50 / +2.08 mm | 0.0 mm | Blocked |
| D03 | Rear | 38.85 mm | Rear fold-deck anti-pinch apron hood | 6.49 mm | +13.21 / +2.64 mm | 0.0 mm | Blocked |
| D03 | Front | 38.85 mm | Front fold-deck bumper & sloped apron hood | 4.36 mm | +18.00 / +7.42 mm | 0.0 mm | Blocked |
| D04 | Rear | 53.75 mm | Rear above-slat anti-pinch roller apron hood | 6.00 mm | +13.00 / +1.71 mm | 0.0 mm | Blocked |
| D04 | Front | 53.75 mm | Front above-slat anti-pinch roller apron hood | 5.15 mm | +13.50 / +2.21 mm | 0.0 mm | Blocked |
| D05 | Rear | 43.75 mm | Rear above-slat anti-pinch roller apron hood | 6.00 mm | +13.00 / +1.71 mm | 0.0 mm | Blocked |
| D05 | Front | 43.75 mm | Front above-slat anti-pinch roller apron hood | 4.94 mm | +13.50 / +2.21 mm | 0.0 mm | Blocked |

All 10 residential deck ends (D01–D05 rear and front) report **0.0 mm** solid roller overlap, positive bare-roller clearance (`>= +12.50 mm`), positive moving rigid-slat corner clearance (`>= +1.71 mm` outside `R_corner = hypot(r + slat_t/2, slat_w/2)`), and above-slat anti-pinch entry openings (`4.36`–`6.49 mm < 12.0 mm`) blocking the `Ø12.0 mm` probe rod in static CAD. Physical roller-apron probe rejection remains unmeasured.

### Stationary rear relief grates (D01, D03, D04, D05)

On D01, D03, D04, and D05, press **Grate** inside **CTP-02** to inspect the stationary rear `potty_relief_grate` openings, closed `potty_gate` rotary drum clearances, and 3D-vs-DXF slot deltas. (D02 uses a continuous perforated drainage belt and has no stationary rear grate.)

| Machine | 3D slot (X × Y mm) | DXF nominal (X × Y mm) | Δ width / span | Drum core clearance | Drum flange clearance | Plenum overlap |
|---|---:|---:|---:|---:|---:|---:|
| D01 | 6 × 24.000 × 484 | 6 × 24.0 × 484 | +0.000 / +0 mm | 42.316 mm | 29.197 mm | 0.0 mm |
| D03 | 6 × 16.000 × 412 | 6 × 16.0 × 412 | +0.000 / +0 mm | 25.152 mm | 13.175 mm | 0.0 mm |
| D04 | 6 × 24.000 × 502 | 6 × 24.0 × 502 | +0.000 / +0 mm | 42.316 mm | 29.197 mm | 0.0 mm |
| D05 | 6 × 24.000 × 470 | 6 × 24.0 × 470 | +0.000 / +0 mm | 33.734 mm | 21.186 mm | 0.0 mm |

All 24 modeled relief-grate slots across D01, D03, D04, and D05 admit both the 4.0 mm no-go blade and the Ø12.0 mm probe rod by design (waste-drop zone separate from the walking slat deck). All 4 3D relief grates match their 3.0 mm 304 stainless DXF plates with `0.000 mm` slot width, span, and thickness deltas and `0.0 mm` carbon-plenum overlap.

### Remaining CTP fixture fits (timer clamp, pedal adapter & plenum shroud)

Select **Timer clamp**, **Pedal adapter**, or **Tracer shroud** (or **CTP-05**) on any residential deck in Godot to view the 2D fixture-fit cross-section derived from `ctp_test_rig.glb` and the host GLB.

| Machine | `sto_drop_timer_mount` (40 mm C-jaw / 76 mm tall / 40 mm open throat) | `pedal_abuse_load_adapter` (44 mm open-front cradle / 8 mm walls) | `smoke_tracer_plenum_shroud` (236 mm aperture / 260 mm flange) |
|---|---|---|---|
| D01 | Front arch stanchion (30 mm, 527 mm span >= 76 mm) mounts laterally through the 40 mm open C-jaw (10 mm snap shim + captive M5 bolt, clears splash guard by 953 mm; zero end-threading). | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Ø180 mm port clears the 236 mm shroud aperture (+56 mm) on the 320 × 260 mm face with zero overhang and zero splash-guard overlap. |
| D02 | Front corner stanchion (28 mm, 632 mm span >= 76 mm) mounts laterally through the 40 mm open C-jaw (12 mm snap shim + captive M5 bolt, clears splash guard by 41 mm; zero end-threading). | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Ø188 mm port clears the 236 mm aperture (+48 mm) through the open rear bulkhead window on the 380 × 260 mm face with zero overhang and zero splash-guard overlap. |
| D03 | Rear dock support leg (stationary) (28 mm, 92 mm span >= 76 mm) mounts laterally through the 40 mm open C-jaw (12 mm snap shim + captive M5 bolt; zero end-threading). | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Ø204 mm cabinet intake clears the 236 mm aperture (+32 mm) on the 330 × 310 mm face with zero overhang and zero splash-guard interference. |
| D04 | Front walk-in portal arch jamb wall (38 mm, 880 mm span >= 76 mm) mounts laterally through the 40 mm open C-jaw (2 mm EPDM pad + twin M5 side pinch screws, clears splash guard by 181 mm; zero end-threading). | Assigned only to D05 (0 W mechanical foot-pedal lockout). | Rooftop Ø224 mm exhaust port clears the 236 mm shroud aperture (+12 mm) with zero flange overhang on the 400 × 340 mm turret (unpin LOUV1 fail-open damper hinge pins for flush anemometer seating). |
| D05 | Front arch stanchion (32 mm, 496 mm span >= 76 mm) mounts laterally through the 40 mm open C-jaw (8 mm snap shim + captive M5 bolt, clears splash guard by 946 mm; zero end-threading). | Slim 44 mm open-front U-cradle (8 mm walls) clears the -Y birch cheek by +3.0 mm flush (+1.0 mm centered on 11.0 mm gap); open -X throat and raised Ø10 mm pin clear the crank arm by +3.0 mm. | Flush exterior -X chimney face (280 × 320 mm, Ø90 mm port) clears the rear frame cutout with zero overhang on the 260 mm flange (+146 mm aperture margin; zero splash-guard overlap; uses EPDM reducer collar). |

These checks evaluate static CAD solids only; fixture tolerance stacks, hand access, and physical bench readings remain unmeasured (`hardware_status: "unmeasured"`, `bench_measurements: []`).

## 4. Protocol assignments

Select a protocol in Godot to inspect its targets and assigned fixtures. All hardware remains unmeasured. A fixture assignment describes the intended comparison only.

### [D01 checklist](D01_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash, and stays at 0 V until every command is off and the deck has been clear for >= 1000 ms; the loads that just open each deck switch add up to <= 4.5 kg |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns and after the E-stop is released, until RST1 is pressed and let go |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 45 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (wide rubber leveling feet and rear wall tether) |

### [D02 checklist](D02_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash, and stays at 0 V until every command is off and the deck has been clear for >= 1000 ms; the loads that just open each deck switch add up to <= 4.5 kg |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.0 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns and after the E-stop is released, until RST1 is pressed and let go; pulling the walk key stops the belt |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 55 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (67.5 kg) with < 3 deg tilt (antislip leveling feet and rear wall antitip brackets) |

### [D03 checklist](D03_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash, and stays at 0 V until every command is off and the deck has been clear for >= 1000 ms; the loads that just open each deck switch add up to <= 4.5 kg |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns and after the E-stop is released, until RST1 is pressed and let go |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 40 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (39.0 kg) with < 3 deg tilt (wall stud french cleat rails with pull type lift springs) |

### [D04 checklist](D04_SHOP_CHECKLIST.md)

| Protocol | Fixture assignment | Target |
|---|---|---|
| CTP-01 | 4-Paw Occupancy & Proof-Load Ballast Cradle, STO Voltage-Divider & Optical Drop-Timer Clamp | Wash/gate actuator rail reads 0 V within <= 25 ms under 5 kg dummy load while MCU commands wash, and stays at 0 V until every command is off and the deck has been clear for >= 1000 ms; the loads that just open each deck switch add up to <= 4.5 kg |
| CTP-02 | Stepped 3.0/3.5/4.0 mm Paw-Pinch Go/No-Go Gauge | <= 3.5 mm slat gap gauge pass + covered roller apron probe clearance |
| CTP-03 | STO Voltage-Divider & Optical Drop-Timer Clamp | Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns and after the E-stop is released, until RST1 is pressed and let go |
| CTP-04 | Thermal Probe & 500 mL Splash Funnel Stand | Series thermal fuse trips <= 40 C on forced heater fault; zero liquid ingress into PSU bay |
| CTP-05 | Anemometer & Smoke-Tracer Plenum Capture Shroud | Inward smoke-tracer draw into carbon plenum at rated 80 CFM target |
| CTP-06 | 4-Paw Occupancy & Proof-Load Ballast Cradle | Static 1.5x max dog load (72.0 kg) with < 3 deg tilt (heavy gravity base with lockable transport casters) |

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
