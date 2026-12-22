# `D02` & `D05` Parametric 2D DXF Fabrication & Engineering Packs

> **Honest Status Boundary:** Personal hobby and learning concept packs developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: "unmeasured"`). DXF plates are conceptual laser/CNC study profiles pending owner engineering review.

## 1. Track Champions Covered

- **Track 1 Automated Home Champion — `D02` Under-Deck Washdown Belt (`Tier A`):** `72.0 kg` reconciled sub-BOM (`48` CAD parts), dual-channel 24 V DC Hardware-STO safety schematic (`docs/schematics/d02_safety_schematic.svg`), and `6` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d02/`).
- **Track 2 Zero-Electronics Champion — `D05` Passive Gravity-Slat Unit (`Tier A`, `0 W`):** `52.0 kg` reconciled sub-BOM (`38` CAD parts), `0 W` purely mechanical deck-weight interlock schematic (`docs/schematics/d05_safety_schematic.svg`), and `6` OpenSCAD-generated 2D CNC/laser DXF plates (`fabrication/d05/`).

## D02 — D02 Under-Deck Washdown Belt (Home Flagship)

- **OpenSCAD 2D Source:** [`cad/dxf/d02_plates.scad`](../cad/dxf/d02_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d02/sub-bom.json`](../machines/d02/sub-bom.json) (`48` CAD parts, `72.0 kg`)
- **Hardware Safety Netlist:** [`machines/d02/safety-wiring.json`](../machines/d02/safety-wiring.json) (`5` single-fault FMEAs, `hardware_status: unmeasured`)

![D02 2D DXF Cut Sheet](dxf_previews/d02_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Entities | Description |
|---|---|---:|---:|---|---:|---|
| [`d02_side_chassis_plate.dxf`](../fabrication/d02/d02_side_chassis_plate.dxf) | `aluminum_6061_t6` | `6.0 mm` | `2` | `1350.0 × 232.0` | `367` | Lower washdown chassis side plate with 6204-2RS drum bores and sump hatch |
| [`d02_sump_drip_pan.dxf`](../fabrication/d02/d02_sump_drip_pan.dxf) | `stainless_304` | `2.0 mm` | `1` | `1260.0 × 648.0` | `272` | Under-deck washdown sump pan blank with Ø60 mm graywater drain port |
| [`d02_perforated_slat_profile.dxf`](../fabrication/d02/d02_perforated_slat_profile.dxf) | `pom_c_acetal` | `14.0 mm` | `29` | `560.0 × 35.0` | `160` | Drainage walking slat template with 3 longitudinal urine channels |
| [`d02_scraper_blade_bar.dxf`](../fabrication/d02/d02_scraper_blade_bar.dxf) | `stainless_304` | `3.0 mm` | `1` | `536.0 × 120.0` | `228` | Solid-waste scraper bar with silicone wiper holes and pivot slots |
| [`d02_carbon_baffle_plate.dxf`](../fabrication/d02/d02_carbon_baffle_plate.dxf) | `aluminum_5052` | `3.0 mm` | `1` | `380.0 × 260.0` | `244` | Rear carbon filter baffle with Ø188 mm 55 CFM impeller intake port |
| [`d02_splash_guard_panel.dxf`](../fabrication/d02/d02_splash_guard_panel.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `1230.0 × 600.0` | `268` | Stepped 600 mm rear leg-lift / 260 mm forward pinch guard contour |

## D05 — D05 Zero-Electronics Passive Gravity-Slat Unit

- **OpenSCAD 2D Source:** [`cad/dxf/d05_plates.scad`](../cad/dxf/d05_plates.scad)
- **Reconciled Sub-BOM:** [`machines/d05/sub-bom.json`](../machines/d05/sub-bom.json) (`38` CAD parts, `52.0 kg`)
- **Hardware Safety Netlist:** [`machines/d05/safety-wiring.json`](../machines/d05/safety-wiring.json) (`5` single-fault FMEAs, `hardware_status: unmeasured`)

![D05 2D DXF Cut Sheet](dxf_previews/d05_plates_sheet.svg)

| DXF Plate | Material | Thickness | Qty | Compiled Size (`W × H` mm) | Entities | Description |
|---|---|---:|---:|---|---:|---|
| [`d05_birch_side_cheek.dxf`](../fabrication/d05/d05_birch_side_cheek.dxf) | `baltic_birch_18mm_sealed` | `18.0 mm` | `2` | `1460.0 × 196.0` | `320` | Sculpted birch side frame with lightening cutout and bearing bores |
| [`d05_eddy_flywheel_disc.dxf`](../fabrication/d05/d05_eddy_flywheel_disc.dxf) | `copper_c110_6mm` | `6.0 mm` | `1` | `190.0 × 190.0` | `312` | Ø190 mm passive magnetic eddy-current drag disc with radial vent slots |
| [`d05_pedal_crank_arm.dxf`](../fabrication/d05/d05_pedal_crank_arm.dxf) | `aluminum_6061_t6` | `8.0 mm` | `1` | `160.0 × 44.0` | `124` | Mechanical crank linkage driving spring-closed rotary odor trapdoor |
| [`d05_weight_interlock_latch.dxf`](../fabrication/d05/d05_weight_interlock_latch.dxf) | `pom_c_acetal` | `10.0 mm` | `1` | `140.0 × 80.0` | `91` | 0 W deck-weight occupancy latch blocking pedal shaft whenever dog stands on deck |
| [`d05_grate_support_frame.dxf`](../fabrication/d05/d05_grate_support_frame.dxf) | `stainless_304` | `3.0 mm` | `1` | `526.0 × 300.0` | `292` | 6-slot 304 stainless rear relief grate with corner alignment bores |
| [`d05_splash_guard_panel.dxf`](../fabrication/d05/d05_splash_guard_panel.dxf) | `polycarbonate_6mm` | `6.0 mm` | `2` | `450.0 × 590.0` | `184` | 590 mm polycarbonate rear leg-lift splash panel with curb slots |

## Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.dxf_packs --check
PYTHONPATH=src python3 -m unittest tests/cad/test_dxf_packs.py -v
```
