# Desktop-FDM 3D-Printable Prototype STL Pack (`D02` & `D05`)

> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Print profiles and mechanical tolerances are pre-prototype guidance pending owner review.

All **8** binary `.stl` files are compiled directly from [`cad/printables/d02_d05_printables.scad`](../cad/printables/d02_d05_printables.scad), verified as single connected manifold bodies (`connected_components == 1`), seated flat at `Z = 0.0 mm`, and sized strictly within a **`250 × 210 × 210 mm`** desktop FDM build volume.

![Desktop-FDM 8-Part Printable STL Kit](../renders/printable_stls_kit.png)

## Printable Part Schedule

| Part ID | Machine | Material | Qty | Dimensions (`X × Y × Z mm`) | Triangles | Print Profile | STL |
|---|---|---|---:|---|---:|---|---|
| `d02_radial_impeller_176mm` | **D02** | `petg_cf` | 1 | `176.0 × 176.0 × 34.0` | 964 | 0.20 mm, 4 walls, 40% infill, tree supports | [`d02_radial_impeller_176mm.stl`](../fabrication/printables/d02_radial_impeller_176mm.stl) |
| `d02_underbelt_glide_rail_clip` | **D02** | `pom_c_or_petg_cf` | 6 | `160.0 × 36.0 × 28.0` | 992 | 0.20 mm, 4 walls, 50% infill, no supports | [`d02_underbelt_glide_rail_clip.stl`](../fabrication/printables/d02_underbelt_glide_rail_clip.stl) |
| `d02_wash_nozzle_manifold_block` | **D02** | `petg_cf` | 2 | `140.0 × 44.0 × 36.0` | 1716 | 0.16 mm, 5 walls, 60% infill, no supports | [`d02_wash_nozzle_manifold_block.stl`](../fabrication/printables/d02_wash_nozzle_manifold_block.stl) |
| `d02_load_cell_isolation_mount` | **D02** | `petg_cf` | 4 | `92.0 × 64.0 × 28.0` | 1240 | 0.20 mm, 4 walls, 50% infill, no supports | [`d02_load_cell_isolation_mount.stl`](../fabrication/printables/d02_load_cell_isolation_mount.stl) |
| `d05_weight_interlock_latch_14mm` | **D05** | `pom_c_or_petg_cf` | 1 | `140.0 × 80.0 × 14.0` | 500 | 0.16 mm, 6 walls, 100% infill, no supports | [`d05_weight_interlock_latch_14mm.stl`](../fabrication/printables/d05_weight_interlock_latch_14mm.stl) |
| `d05_curved_glide_rail_segment` | **D05** | `pom_c_or_petg_cf` | 6 | `190.0 × 35.0 × 32.0` | 1274 | 0.20 mm, 4 walls, 50% infill, no supports | [`d05_curved_glide_rail_segment.stl`](../fabrication/printables/d05_curved_glide_rail_segment.stl) |
| `d05_eddy_caliper_magnet_carrier` | **D05** | `petg_cf` | 1 | `112.0 × 68.0 × 46.0` | 940 | 0.20 mm, 5 walls, 60% infill, no supports | [`d05_eddy_caliper_magnet_carrier.stl`](../fabrication/printables/d05_eddy_caliper_magnet_carrier.stl) |
| `d05_charcoal_chimney_cartridge` | **D05** | `petg_cf` | 1 | `120.0 × 180.0 × 140.0` | 1448 | 0.24 mm, 3 walls, 25% infill, no supports | [`d05_charcoal_chimney_cartridge.stl`](../fabrication/printables/d05_charcoal_chimney_cartridge.stl) |

## Verification Commands

```bash
PYTHONPATH=src python3 -m dog_machines.printable_stls --check
PYTHONPATH=src python3 -m unittest tests/unit/test_printable_stls.py tests/cad/test_printable_stls.py -v
```
