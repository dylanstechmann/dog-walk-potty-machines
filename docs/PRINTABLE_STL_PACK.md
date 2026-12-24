# Desktop-FDM 3D-Printable Prototype STL Pack (`D01`–`D05`, All 5 Residential Concepts)

> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Print profiles and mechanical tolerances are pre-prototype guidance pending owner review.

All **20** binary `.stl` files are compiled directly from [`cad/printables/d01_printables.scad`](../cad/printables/d01_printables.scad), [`cad/printables/d02_d05_printables.scad`](../cad/printables/d02_d05_printables.scad), [`cad/printables/d03_printables.scad`](../cad/printables/d03_printables.scad), and [`cad/printables/d04_printables.scad`](../cad/printables/d04_printables.scad), verified as single connected manifold bodies (`connected_components == 1`), seated flat at `Z = 0.0 mm`, sized strictly within a **`250 × 210 × 210 mm`** desktop FDM build volume, and packed into an interactive 4×5 multi-node PBR platter [`godot/assets/models/printable_stls_kit.glb`](../godot/assets/models/printable_stls_kit.glb) viewable in Godot 4.7.2 via **Print Kit (`P`)**.

![Desktop-FDM 20-Part Printable STL Kit](../renders/printable_stls_kit.png)

## Printable Part Schedule

| Part ID | Machine | Material | Qty | Dimensions (`X × Y × Z mm`) | Triangles | Print Profile | STL |
|---|---|---|---:|---|---:|---|---|
| `d01_45cfm_radial_impeller_168mm` | **D01** | `petg_cf` | 1 | `168.0 × 168.0 × 30.0` | 2136 | 0.20 mm, 4 walls, 40% infill, tree supports | [`d01_45cfm_radial_impeller_168mm.stl`](../fabrication/printables/d01_45cfm_radial_impeller_168mm.stl) |
| `d01_tether_breakaway_clip_15n` | **D01** | `petg_cf` | 2 | `84.0 × 46.0 × 26.0` | 1244 | 0.16 mm, 5 walls, 60% infill, no supports | [`d01_tether_breakaway_clip_15n.stl`](../fabrication/printables/d01_tether_breakaway_clip_15n.stl) |
| `d01_slat_end_shroud_clip` | **D01** | `pom_c_or_petg_cf` | 6 | `108.0 × 44.0 × 30.0` | 1036 | 0.20 mm, 4 walls, 50% infill, no supports | [`d01_slat_end_shroud_clip.stl`](../fabrication/printables/d01_slat_end_shroud_clip.stl) |
| `d01_twist_bagger_funnel_collar` | **D01** | `petg_cf` | 1 | `136.0 × 136.0 × 38.0` | 992 | 0.20 mm, 4 walls, 40% infill, no supports | [`d01_twist_bagger_funnel_collar.stl`](../fabrication/printables/d01_twist_bagger_funnel_collar.stl) |
| `d02_radial_impeller_176mm` | **D02** | `petg_cf` | 1 | `176.0 × 176.0 × 34.0` | 964 | 0.20 mm, 4 walls, 40% infill, tree supports | [`d02_radial_impeller_176mm.stl`](../fabrication/printables/d02_radial_impeller_176mm.stl) |
| `d02_underbelt_glide_rail_clip` | **D02** | `pom_c_or_petg_cf` | 6 | `160.0 × 46.0 × 28.0` | 932 | 0.20 mm, 4 walls, 50% infill, no supports | [`d02_underbelt_glide_rail_clip.stl`](../fabrication/printables/d02_underbelt_glide_rail_clip.stl) |
| `d02_wash_nozzle_manifold_block` | **D02** | `petg_cf` | 2 | `140.0 × 44.0 × 36.0` | 1716 | 0.16 mm, 5 walls, 60% infill, no supports | [`d02_wash_nozzle_manifold_block.stl`](../fabrication/printables/d02_wash_nozzle_manifold_block.stl) |
| `d02_load_cell_isolation_mount` | **D02** | `petg_cf` | 4 | `92.0 × 64.0 × 28.0` | 1240 | 0.20 mm, 4 walls, 50% infill, no supports | [`d02_load_cell_isolation_mount.stl`](../fabrication/printables/d02_load_cell_isolation_mount.stl) |
| `d03_40cfm_radial_impeller_190mm` | **D03** | `petg_cf` | 1 | `190.0 × 190.0 × 32.0` | 2136 | 0.20 mm, 4 walls, 40% infill, tree supports | [`d03_40cfm_radial_impeller_190mm.stl`](../fabrication/printables/d03_40cfm_radial_impeller_190mm.stl) |
| `d03_stow_interlock_cam_bracket` | **D03** | `petg_cf` | 1 | `96.0 × 64.0 × 28.0` | 1404 | 0.16 mm, 5 walls, 60% infill, no supports | [`d03_stow_interlock_cam_bracket.stl`](../fabrication/printables/d03_stow_interlock_cam_bracket.stl) |
| `d03_compact_mist_nozzle_block` | **D03** | `petg_cf` | 1 | `120.0 × 40.0 × 32.0` | 1652 | 0.16 mm, 5 walls, 60% infill, no supports | [`d03_compact_mist_nozzle_block.stl`](../fabrication/printables/d03_compact_mist_nozzle_block.stl) |
| `d03_fold_latch_detent_housing` | **D03** | `pom_c_or_petg_cf` | 2 | `88.0 × 56.0 × 34.0` | 956 | 0.16 mm, 5 walls, 80% infill, no supports | [`d03_fold_latch_detent_housing.stl`](../fabrication/printables/d03_fold_latch_detent_housing.stl) |
| `d04_80cfm_turret_impeller_204mm` | **D04** | `petg_cf` | 1 | `204.0 × 204.0 × 44.0` | 2136 | 0.20 mm, 4 walls, 45% infill, tree supports | [`d04_80cfm_turret_impeller_204mm.stl`](../fabrication/printables/d04_80cfm_turret_impeller_204mm.stl) |
| `d04_louver_fail_open_hinge_bracket` | **D04** | `petg_cf` | 2 | `96.0 × 48.0 × 32.0` | 1236 | 0.16 mm, 5 walls, 60% infill, no supports | [`d04_louver_fail_open_hinge_bracket.stl`](../fabrication/printables/d04_louver_fail_open_hinge_bracket.stl) |
| `d04_hepa_carbon_filter_latch` | **D04** | `petg` | 4 | `74.0 × 36.0 × 26.0` | 692 | 0.20 mm, 4 walls, 50% infill, no supports | [`d04_hepa_carbon_filter_latch.stl`](../fabrication/printables/d04_hepa_carbon_filter_latch.stl) |
| `d04_open_portal_breakbeam_hood` | **D04** | `petg_cf` | 2 | `86.0 × 52.0 × 38.0` | 976 | 0.20 mm, 4 walls, 50% infill, no supports | [`d04_open_portal_breakbeam_hood.stl`](../fabrication/printables/d04_open_portal_breakbeam_hood.stl) |
| `d05_weight_interlock_latch_14mm` | **D05** | `pom_c_or_petg_cf` | 1 | `140.0 × 80.0 × 14.0` | 500 | 0.16 mm, 6 walls, 100% infill, no supports | [`d05_weight_interlock_latch_14mm.stl`](../fabrication/printables/d05_weight_interlock_latch_14mm.stl) |
| `d05_curved_glide_rail_segment` | **D05** | `pom_c_or_petg_cf` | 6 | `190.0 × 38.0 × 32.0` | 1244 | 0.20 mm, 4 walls, 50% infill, no supports | [`d05_curved_glide_rail_segment.stl`](../fabrication/printables/d05_curved_glide_rail_segment.stl) |
| `d05_eddy_caliper_magnet_carrier` | **D05** | `petg_cf` | 1 | `124.0 × 68.0 × 46.0` | 972 | 0.20 mm, 5 walls, 60% infill, no supports | [`d05_eddy_caliper_magnet_carrier.stl`](../fabrication/printables/d05_eddy_caliper_magnet_carrier.stl) |
| `d05_charcoal_chimney_cartridge` | **D05** | `petg_cf` | 1 | `128.0 × 192.0 × 134.0` | 1292 | 0.24 mm, 3 walls, 25% infill, no supports | [`d05_charcoal_chimney_cartridge.stl`](../fabrication/printables/d05_charcoal_chimney_cartridge.stl) |

## Assembly Fit Notes (FDM Prototype vs CNC Plate)

- **D05 Latch Clevis Stack (`d05_weight_interlock_latch_14mm` vs `d05_weight_interlock_latch.dxf`):** The desktop-FDM prototype latch is intentionally thickened to `14.0 mm` (with a `16.0 mm` neck) to compensate for PETG-CF layer anisotropy, whereas the CNC POM-C DXF plate is `10.0 mm` thick. When test-fitting the FDM latch on the `FJ-D05-04` `M6` shoulder bolt, widen the clevis spacer stack by `+4.0 mm` (`>= 14.5 mm` clear jaw width) and shorten/swap to the `10.0 mm` stack when transitioning to the CNC POM-C latch.
- **Zero Degenerate Triangles:** Every STL is verified at build and `--check` time to have `connected_components == 1` and `degenerate_triangle_count == 0`.

## Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.printable_stls --check
PYTHONPATH=src python3 -m unittest tests/unit/test_printable_stls.py tests/cad/test_printable_stls.py -v
```
