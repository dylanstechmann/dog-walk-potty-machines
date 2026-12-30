# `D01`–`D05` Parametric 2D DXF Fabrication & Engineering Packs (All 5 Residential Concepts)

> **Honest Status Boundary:** Personal hobby and learning concept packs developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`). DXF plates are conceptual laser/CNC study profiles pending owner engineering review.

## 1. Residential Home Concepts Covered (5/5 Complete: 3 Tier A + 2 Tier B)

- **Track 1 Dog-Paced Slat-Mill — `D01` Rear Potty-Dock Slat-Mill (`Tier A`):** `74.1 kg` reconciled sub-BOM (`64` CAD parts, `0 W` dog-paced slat deck + `45 CFM` rear carbon dock), dual-channel 24 V DC Hardware-STO schematic (`docs/schematics/d01_safety_schematic.svg`), and `8` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d01/`).
- **Track 1 Automated Home Flagship — `D02` Under-Deck Washdown Belt (`Tier B`, over the 80 kg limit):** `96.9 kg` reconciled sub-BOM (`84` CAD parts), dual-channel 24 V DC Hardware-STO safety schematic (`docs/schematics/d02_safety_schematic.svg`), and `7` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d02/`).
- **Track 1 Compact Apartment Champion — `D03` Wall-Mount Fold-Away Station (`Tier A`):** `60.5 kg` reconciled sub-BOM (`63` CAD parts, folds to `757 mm` from the wall, for dogs `<= 26 kg`), dual-channel 24 V DC Hardware-STO + `STOW1` fold-interlock schematic (`docs/schematics/d03_safety_schematic.svg`), and `8` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d03/`).
- **Track 1 Acoustic & HEPA Booth — `D04` Enclosed Carbon-Pod Booth (`Tier B Conditional Home`):** `119.8 kg` reconciled sub-BOM (`66` CAD parts, `46 dBA` acoustic shell, `80 CFM` dual-stage HEPA + `2.5 kg` carbon turret, `1.15 kg` fail-open rooftop louver/impeller -> honest Tier B rating), dual-channel 24 V DC Hardware-STO schematic (`docs/schematics/d04_safety_schematic.svg`), and `8` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d04/`).
- **Track 2 Zero-Electronics Champion — `D05` Passive Gravity-Slat Unit (`Tier A`, `0 W`):** `56.6 kg` reconciled sub-BOM (`60` CAD parts), `0 W` purely mechanical deck-weight interlock schematic (`docs/schematics/d05_safety_schematic.svg`), and `6` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d05/`).

## D01 Rear Potty-Dock Slat-Mill

- **OpenSCAD 2D Source:** [`cad/dxf/d01_plates.scad`](../cad/dxf/d01_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d01/sub-bom.json`](../machines/d01/sub-bom.json) (`64` CAD parts, `74.1 kg`)
- **Hardware Safety Netlist:** [`machines/d01/safety-wiring.json`](../machines/d01/safety-wiring.json) (`10` single-fault FMEAs, `hardware_status: unmeasured`)

![D01 2D DXF Cut Sheet](dxf_previews/d01_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Closed Loops | Description |
|---|---|---:|---:|---|---:|---|
| [`d01_chassis_side_rail_plate.dxf`](../fabrication/d01/d01_chassis_side_rail_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `1484.0 × 196.0` | `19` | Lower chassis side rail with the rotary drum's Ø35 mm H7 6202-2RS bore, rear drawer bay and holes for the angles that carry the eight deck switches |
| [`d01_belt_side_plate.dxf`](../fabrication/d01/d01_belt_side_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `870.0 × 68.0` | `13` | Side plate of the sprung belt, with Ø35 mm H7 6202-2RS bores 772 mm apart for the rollers. It carries the tie-bars and both hoods and rests on two deck switches |
| [`d01_dock_tray.dxf`](../fabrication/d01/d01_dock_tray.dxf) | `stainless_304` | `3.0 mm` | `1` | `604.0 × 376.0` | `7` | Tray that carries the relief grate and fills the space around it. It rests on four deck switches |
| [`d01_rear_sump_funnel_blank.dxf`](../fabrication/d01/d01_rear_sump_funnel_blank.dxf) | `stainless_304` | `2.0 mm` | `1` | `560.0 × 360.0` | `10` | Sloped rear under-dock 304 stainless funnel blank with Ø48 mm sealed urine-bottle quick-disconnect port |
| [`d01_rear_potty_relief_grate.dxf`](../fabrication/d01/d01_rear_potty_relief_grate.dxf) | `stainless_304` | `3.0 mm` | `1` | `548.0 × 320.0` | `11` | 6-slot 304 stainless stationary rear relief grate (0.0695 m^2 open area for 0.306 m/s inward capture draw at 45 CFM) |
| [`d01_carbon_plenum_baffle.dxf`](../fabrication/d01/d01_carbon_plenum_baffle.dxf) | `aluminum_5052` | `3.0 mm` | `1` | `320.0 × 260.0` | `10` | Rear carbon filter bulkhead baffle with Ø180 mm 45 CFM radial impeller intake port |
| [`d01_tpe_birch_slat_core.dxf`](../fabrication/d01/d01_tpe_birch_slat_core.dxf) | `baltic_birch_12mm_sealed` | `12.0 mm` | `42` | `560.0 × 38.5` | `5` | 12 mm sealed Baltic birch walking slat core (full 42-slat continuous track loop; 2 mm vulcanized TPE tread; 3.5 mm nominal gap on 42 mm pitch) |
| [`d01_rear_splash_guard_panel.dxf`](../fabrication/d01/d01_rear_splash_guard_panel.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `342.0 × 600.0` | `7` | Removable 342 mm-wide x 600 mm-tall polycarbonate side leg-lift splash panel matching 3D d01_safety_guard |

## D02 Under-Deck Washdown Belt (Home Flagship)

- **OpenSCAD 2D Source:** [`cad/dxf/d02_plates.scad`](../cad/dxf/d02_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d02/sub-bom.json`](../machines/d02/sub-bom.json) (`84` CAD parts, `96.9 kg`)
- **Hardware Safety Netlist:** [`machines/d02/safety-wiring.json`](../machines/d02/safety-wiring.json) (`14` single-fault FMEAs, `hardware_status: unmeasured`)

![D02 2D DXF Cut Sheet](dxf_previews/d02_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Closed Loops | Description |
|---|---|---:|---:|---|---:|---|
| [`d02_side_chassis_plate.dxf`](../fabrication/d02/d02_side_chassis_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `1350.0 × 232.0` | `17` | Lower washdown chassis side plate with an 84 mm drawer bay and holes for the angles that carry the four deck switches |
| [`d02_belt_side_plate.dxf`](../fabrication/d02/d02_belt_side_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `1182.0 × 143.5` | `12` | Side plate of the sprung belt, with Ø47 mm H7 6204-2RS bores 1118 mm apart for the rollers. It carries the crossbars, both hoods and the scraper and rests on two deck switches |
| [`d02_sump_drip_pan.dxf`](../fabrication/d02/d02_sump_drip_pan.dxf) | `stainless_304` | `2.0 mm` | `1` | `1260.0 × 648.0` | `11` | Under-deck washdown sump pan blank with Ø60 mm graywater drain port |
| [`d02_perforated_slat_profile.dxf`](../fabrication/d02/d02_perforated_slat_profile.dxf) | `pom_c_acetal` | `14.0 mm` | `65` | `560.0 × 35.0` | `6` | Drainage walking slat with 3 longitudinal urine channels (full 65-slat loop on 38 mm pitch) |
| [`d02_scraper_blade_bar.dxf`](../fabrication/d02/d02_scraper_blade_bar.dxf) | `stainless_304` | `3.0 mm` | `1` | `536.0 × 120.0` | `9` | Solid-waste scraper bar with silicone wiper holes and pivot slots |
| [`d02_carbon_baffle_plate.dxf`](../fabrication/d02/d02_carbon_baffle_plate.dxf) | `aluminum_5052` | `3.0 mm` | `1` | `380.0 × 260.0` | `10` | Rear carbon filter baffle with Ø188 mm 55 CFM impeller intake port |
| [`d02_splash_guard_panel.dxf`](../fabrication/d02/d02_splash_guard_panel.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `1136.0 × 600.0` | `9` | Stepped 1136 mm-wide (706 mm rear / 430 mm front) x 600 mm-tall polycarbonate splash guard matching 3D d02_safety_guard |

## D03 Wall-Mount Fold-Away Apartment Station

- **OpenSCAD 2D Source:** [`cad/dxf/d03_plates.scad`](../cad/dxf/d03_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d03/sub-bom.json`](../machines/d03/sub-bom.json) (`63` CAD parts, `60.5 kg`)
- **Hardware Safety Netlist:** [`machines/d03/safety-wiring.json`](../machines/d03/safety-wiring.json) (`10` single-fault FMEAs, `hardware_status: unmeasured`)

![D03 2D DXF Cut Sheet](dxf_previews/d03_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Closed Loops | Description |
|---|---|---:|---:|---|---:|---|
| [`d03_wall_cabinet_side_panel.dxf`](../fabrication/d03/d03_wall_cabinet_side_panel.dxf) | `baltic_birch_18mm_sealed` | `18.0 mm` | `2` | `1280.0 × 280.0` | `11` | 280 mm deep wall cabinet side panel with upper carbon scrubber bay and hinge gusset bores |
| [`d03_french_cleat_wall_bar.dxf`](../fabrication/d03/d03_french_cleat_wall_bar.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `620.0 × 70.0` | `9` | Wall-stud French-cleat rail with 406.4 mm (16 in) stud-center M8 lag-bolt slots |
| [`d03_fold_deck_side_rail.dxf`](../fabrication/d03/d03_fold_deck_side_rail.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `726.0 × 72.0` | `11` | 726 mm fold-away deck side rail with a rounded hinge end, Ø12 mm hinge pivot bore, lift-spring pin bore, and holes for the angles that carry two deck switches |
| [`d03_belt_side_plate.dxf`](../fabrication/d03/d03_belt_side_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `592.0 × 84.0` | `13` | Side plate of the sprung belt, with Ø35 mm H7 6202-2RS bores 540 mm apart for the rollers. It carries both hoods and rests on two deck switches in the folding deck |
| [`d03_dock_tray.dxf`](../fabrication/d03/d03_dock_tray.dxf) | `stainless_304` | `3.0 mm` | `1` | `552.0 × 232.0` | `7` | Tray that carries the relief grate and fills the space around it. It rests on four deck switches |
| [`d03_relief_grate_compact.dxf`](../fabrication/d03/d03_relief_grate_compact.dxf) | `stainless_304` | `3.0 mm` | `1` | `464.0 × 200.0` | `11` | 6-slot 304 stainless compact rear relief grate with corner alignment dowel bores |
| [`d03_carbon_tower_baffle.dxf`](../fabrication/d03/d03_carbon_tower_baffle.dxf) | `aluminum_5052` | `3.0 mm` | `1` | `330.0 × 310.0` | `10` | Upper wall-cabinet carbon baffle with Ø204 mm 40 CFM impeller intake port |
| [`d03_splash_pane_and_wing.dxf`](../fabrication/d03/d03_splash_pane_and_wing.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `740.0 × 500.0` | `29` | Clear polycarbonate side splash panel. A 3 mm slot parts it into a fixed 221 mm rear pane and a 516 mm wing that swings in behind the folding deck |

## D04 Enclosed Carbon-Pod Walk & Relief Booth

- **OpenSCAD 2D Source:** [`cad/dxf/d04_plates.scad`](../cad/dxf/d04_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d04/sub-bom.json`](../machines/d04/sub-bom.json) (`66` CAD parts, `119.8 kg`)
- **Hardware Safety Netlist:** [`machines/d04/safety-wiring.json`](../machines/d04/safety-wiring.json) (`10` single-fault FMEAs, `hardware_status: unmeasured`)

![D04 2D DXF Cut Sheet](dxf_previews/d04_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Closed Loops | Description |
|---|---|---:|---:|---|---:|---|
| [`d04_base_plinth_side_plate.dxf`](../fabrication/d04/d04_base_plinth_side_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `1560.0 × 192.0` | `19` | Lower booth plinth side plate with the rotary drum's Ø35 mm H7 bore, 310x84 mm rear waste drawer bay and holes for the angles that carry the eight deck switches |
| [`d04_belt_side_plate.dxf`](../fabrication/d04/d04_belt_side_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `892.0 × 68.0` | `13` | Side plate of the sprung belt, with Ø35 mm H7 6202-2RS bores 792 mm apart for the rollers. It carries the tie-bars and both hoods and rests on two deck switches |
| [`d04_dock_tray.dxf`](../fabrication/d04/d04_dock_tray.dxf) | `stainless_304` | `3.0 mm` | `1` | `612.0 × 449.0` | `7` | Tray that carries the relief grate and fills the plinth from the rear wall to the belt. It rests on four deck switches |
| [`d04_acoustic_arch_side_frame.dxf`](../fabrication/d04/d04_acoustic_arch_side_frame.dxf) | `aluminum_5052` | `6.0 mm` | `2` | `1540.0 × 960.0` | `10` | Semi-enclosed 5052-H32 acoustic booth arch side frame with 820x580 mm panoramic side viewing cutout |
| [`d04_booth_relief_grate.dxf`](../fabrication/d04/d04_booth_relief_grate.dxf) | `stainless_304` | `3.0 mm` | `1` | `566.0 × 320.0` | `11` | 6-slot 304 stainless self-rinsing booth relief grate (0.0721 m^2 open area for 0.524 m/s inward draw at 80 CFM) |
| [`d04_rooftop_turret_baffle.dxf`](../fabrication/d04/d04_rooftop_turret_baffle.dxf) | `aluminum_5052` | `3.0 mm` | `1` | `400.0 × 340.0` | `10` | Rooftop dual-stage HEPA + 2.5 kg carbon turret bulkhead baffle with Ø224 mm 80 CFM radial impeller intake port |
| [`d04_tpe_birch_slat_core.dxf`](../fabrication/d04/d04_tpe_birch_slat_core.dxf) | `baltic_birch_12mm_sealed` | `12.0 mm` | `43` | `580.0 × 38.5` | `5` | 12 mm sealed Baltic birch walking slat core (full 43-slat continuous track loop; 3.5 mm nominal gap on 42 mm pitch) |
| [`d04_interior_splash_liner.dxf`](../fabrication/d04/d04_interior_splash_liner.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `440.0 × 760.0` | `7` | Washable 440 mm-wide x 760 mm-tall clear polycarbonate interior leg-lift splash panel with bottom curb mounting slots |

## D05 Zero-Electronics Passive Gravity-Slat Unit

- **OpenSCAD 2D Source:** [`cad/dxf/d05_plates.scad`](../cad/dxf/d05_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d05/sub-bom.json`](../machines/d05/sub-bom.json) (`60` CAD parts, `56.6 kg`)
- **Hardware Safety Netlist:** [`machines/d05/safety-wiring.json`](../machines/d05/safety-wiring.json) (`5` single-fault FMEAs, `hardware_status: unmeasured`)

![D05 2D DXF Cut Sheet](dxf_previews/d05_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Closed Loops | Description |
|---|---|---:|---:|---|---:|---|
| [`d05_birch_side_cheek.dxf`](../fabrication/d05/d05_birch_side_cheek.dxf) | `baltic_birch_18mm_sealed` | `18.0 mm` | `2` | `1460.0 × 196.0` | `13` | Rev B sculpted birch side cheek with Ø42 mm flanged steel H7 sleeve bores and Z=152 mm rotary bore |
| [`d05_eddy_flywheel_disc.dxf`](../fabrication/d05/d05_eddy_flywheel_disc.dxf) | `copper_c110_6mm` | `6.0 mm` | `1` | `190.0 × 190.0` | `12` | Ø190 mm passive magnetic eddy-current drag disc with radial vent slots |
| [`d05_pedal_crank_arm.dxf`](../fabrication/d05/d05_pedal_crank_arm.dxf) | `aluminum_6061_t6` | `8.0 mm` | `1` | `160.0 × 44.0` | `5` | Mechanical crank linkage driving spring-closed rotary odor trapdoor |
| [`d05_weight_interlock_latch.dxf`](../fabrication/d05/d05_weight_interlock_latch.dxf) | `pom_c_acetal` | `10.0 mm` | `1` | `140.0 × 80.0` | `3` | Rev B 0 W deck-weight latch cam (>= 14 mm reinforced neck engaging keyed Ø90 mm stop collar) |
| [`d05_grate_support_frame.dxf`](../fabrication/d05/d05_grate_support_frame.dxf) | `stainless_304` | `3.0 mm` | `1` | `526.0 × 300.0` | `11` | 6-slot 304 stainless rear relief grate with corner alignment bores |
| [`d05_splash_guard_panel.dxf`](../fabrication/d05/d05_splash_guard_panel.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `348.0 × 590.0` | `7` | 348 mm-wide x 590 mm-tall polycarbonate rear leg-lift splash panel matching 3D d05_safety_guard |

## Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.dxf_packs --check
PYTHONPATH=src python3 -m unittest tests/cad/test_dxf_packs.py -v
```
