# CNC / Laser Stock Sheet Nesting & Material Utilization (`D01`–`D05`, All 5 Residential Concepts)

> **Honest Status Boundary:** Personal hobby concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, zero pricing/currency). Sheet counts and nesting layouts are pre-prototype planning estimates pending owner review.

Every tracked 2D DXF plate in `fabrication/d01/` through `fabrication/d05/` is expanded by its exact per-unit `qty` and deterministically bin-packed onto standard stock sheets enforcing **`12.0 mm` edge margins** and process kerf (**`2.0 mm`** fiber laser/waterjet for metals, **`6.35 mm`** 1/4-in CNC router for Baltic birch, POM-C, and polycarbonate).

## D01 Stock Sheet Nesting (`6` Sheets · `49` Part Instances · `26.1%` BBox Utilization)

![D01 Stock Sheet Nesting](nesting/d01_stock_nesting.svg)

| Sheet ID | Stock Sheet | Material | Thick (mm) | Process | Kerf (mm) | Parts | BBox Util |
|---|---|---|---:|---|---:|---:|---:|
| `NEST-D01-G01-S01` | 4x8 ft 6061-T6 Sheet (2440 x 1220 x 6 mm) | `aluminum_6061_t6` | 6.0 | `waterjet_or_cnc_mill` | 2.00 | 2 | `19.5%` |
| `NEST-D01-G02-S01` | 2x4 ft 304 SS Sheet (1220 x 610 x 2 mm) | `stainless_304` | 2.0 | `fiber_laser` | 2.00 | 1 | `27.1%` |
| `NEST-D01-G03-S01` | 2x4 ft 304 SS Sheet (1220 x 610 x 3 mm) | `stainless_304` | 3.0 | `fiber_laser` | 2.00 | 1 | `23.6%` |
| `NEST-D01-G04-S01` | 2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm) | `aluminum_5052` | 3.0 | `fiber_laser` | 2.00 | 1 | `11.2%` |
| `NEST-D01-G05-S01` | 5x5 ft European Baltic Birch (1525 x 1525 x 12 mm) | `baltic_birch_12mm_sealed` | 12.0 | `cnc_router_1_4in_compression` | 6.35 | 42 | `38.9%` |
| `NEST-D01-G06-S01` | 4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm) | `polycarbonate_6mm` | 6.0 | `cnc_router_1_4in_o_flute` | 6.35 | 2 | `27.6%` |

## D02 Stock Sheet Nesting (`8` Sheets · `72` Part Instances · `33.5%` BBox Utilization)

![D02 Stock Sheet Nesting](nesting/d02_stock_nesting.svg)

| Sheet ID | Stock Sheet | Material | Thick (mm) | Process | Kerf (mm) | Parts | BBox Util |
|---|---|---|---:|---|---:|---:|---:|
| `NEST-D02-G01-S01` | 4x8 ft 6061-T6 Sheet (2440 x 1220 x 6 mm) | `aluminum_6061_t6` | 6.0 | `waterjet_or_cnc_mill` | 2.00 | 2 | `21.0%` |
| `NEST-D02-G02-S01` | 4x8 ft 304 SS Sheet (2440 x 1220 x 2 mm) | `stainless_304` | 2.0 | `fiber_laser` | 2.00 | 1 | `27.4%` |
| `NEST-D02-G03-S01` | 2x4 ft POM-C Plate (1220 x 610 x 14 mm) | `pom_c_acetal` | 14.0 | `cnc_router_1_4in_endmill` | 6.35 | 29 | `76.4%` |
| `NEST-D02-G03-S02` | 2x4 ft POM-C Plate (1220 x 610 x 14 mm) | `pom_c_acetal` | 14.0 | `cnc_router_1_4in_endmill` | 6.35 | 29 | `76.4%` |
| `NEST-D02-G03-S03` | 2x4 ft POM-C Plate (1220 x 610 x 14 mm) | `pom_c_acetal` | 14.0 | `cnc_router_1_4in_endmill` | 6.35 | 7 | `18.4%` |
| `NEST-D02-G04-S01` | 2x4 ft 304 SS Sheet (1220 x 610 x 3 mm) | `stainless_304` | 3.0 | `fiber_laser` | 2.00 | 1 | `8.6%` |
| `NEST-D02-G05-S01` | 2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm) | `aluminum_5052` | 3.0 | `fiber_laser` | 2.00 | 1 | `13.3%` |
| `NEST-D02-G06-S01` | 4x8 ft Polycarbonate Sheet (2440 x 1220 x 6 mm) | `polycarbonate_6mm` | 6.0 | `cnc_router_1_4in_o_flute` | 6.35 | 2 | `45.8%` |

## D03 Stock Sheet Nesting (`5` Sheets · `10` Part Instances · `30.5%` BBox Utilization)

![D03 Stock Sheet Nesting](nesting/d03_stock_nesting.svg)

| Sheet ID | Stock Sheet | Material | Thick (mm) | Process | Kerf (mm) | Parts | BBox Util |
|---|---|---|---:|---|---:|---:|---:|
| `NEST-D03-G01-S01` | 5x5 ft European Baltic Birch (1525 x 1525 x 18 mm) | `baltic_birch_18mm_sealed` | 18.0 | `cnc_router_1_4in_compression` | 6.35 | 2 | `30.8%` |
| `NEST-D03-G02-S01` | 2x4 ft 6061-T6 Sheet (1220 x 610 x 6 mm) | `aluminum_6061_t6` | 6.0 | `waterjet_or_cnc_mill` | 2.00 | 4 | `25.7%` |
| `NEST-D03-G03-S01` | 2x4 ft 304 SS Sheet (1220 x 610 x 3 mm) | `stainless_304` | 3.0 | `fiber_laser` | 2.00 | 1 | `12.5%` |
| `NEST-D03-G04-S01` | 2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm) | `aluminum_5052` | 3.0 | `fiber_laser` | 2.00 | 1 | `13.8%` |
| `NEST-D03-G05-S01` | 4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm) | `polycarbonate_6mm` | 6.0 | `cnc_router_1_4in_o_flute` | 6.35 | 2 | `49.7%` |

## D04 Stock Sheet Nesting (`7` Sheets · `51` Part Instances · `38.7%` BBox Utilization)

![D04 Stock Sheet Nesting](nesting/d04_stock_nesting.svg)

| Sheet ID | Stock Sheet | Material | Thick (mm) | Process | Kerf (mm) | Parts | BBox Util |
|---|---|---|---:|---|---:|---:|---:|
| `NEST-D04-G01-S01` | 4x8 ft 6061-T6 Sheet (2440 x 1220 x 6 mm) | `aluminum_6061_t6` | 6.0 | `waterjet_or_cnc_mill` | 2.00 | 2 | `20.1%` |
| `NEST-D04-G02-S01` | 4x8 ft 5052-H32 Sheet (2440 x 1220 x 6 mm) | `aluminum_5052` | 6.0 | `waterjet_or_cnc_mill` | 2.00 | 1 | `49.7%` |
| `NEST-D04-G02-S02` | 4x8 ft 5052-H32 Sheet (2440 x 1220 x 6 mm) | `aluminum_5052` | 6.0 | `waterjet_or_cnc_mill` | 2.00 | 1 | `49.7%` |
| `NEST-D04-G03-S01` | 2x4 ft 304 SS Sheet (1220 x 610 x 3 mm) | `stainless_304` | 3.0 | `fiber_laser` | 2.00 | 1 | `24.3%` |
| `NEST-D04-G04-S01` | 2x4 ft 5052-H32 Sheet (1220 x 610 x 3 mm) | `aluminum_5052` | 3.0 | `fiber_laser` | 2.00 | 1 | `18.3%` |
| `NEST-D04-G05-S01` | 5x5 ft European Baltic Birch (1525 x 1525 x 12 mm) | `baltic_birch_12mm_sealed` | 12.0 | `cnc_router_1_4in_compression` | 6.35 | 43 | `41.3%` |
| `NEST-D04-G06-S01` | 4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm) | `polycarbonate_6mm` | 6.0 | `cnc_router_1_4in_o_flute` | 6.35 | 2 | `44.9%` |

## D05 Stock Sheet Nesting (`6` Sheets · `8` Part Instances · `24.7%` BBox Utilization)

![D05 Stock Sheet Nesting](nesting/d05_stock_nesting.svg)

| Sheet ID | Stock Sheet | Material | Thick (mm) | Process | Kerf (mm) | Parts | BBox Util |
|---|---|---|---:|---|---:|---:|---:|
| `NEST-D05-G01-S01` | 5x5 ft European Baltic Birch (1525 x 1525 x 18 mm) | `baltic_birch_18mm_sealed` | 18.0 | `cnc_router_1_4in_compression` | 6.35 | 2 | `24.6%` |
| `NEST-D05-G02-S01` | 12x12 in C110 Copper Plate (305 x 305 x 6 mm) | `copper_c110_6mm` | 6.0 | `waterjet` | 2.00 | 1 | `38.8%` |
| `NEST-D05-G03-S01` | 12x12 in 6061-T6 Plate (305 x 305 x 8 mm) | `aluminum_6061_t6` | 8.0 | `waterjet_or_cnc_mill` | 2.00 | 1 | `7.6%` |
| `NEST-D05-G04-S01` | 12x12 in POM-C Plate (305 x 305 x 10 mm) | `pom_c_acetal` | 10.0 | `cnc_router_1_4in_endmill` | 6.35 | 1 | `12.0%` |
| `NEST-D05-G05-S01` | 2x4 ft 304 SS Sheet (1220 x 610 x 3 mm) | `stainless_304` | 3.0 | `fiber_laser` | 2.00 | 1 | `21.2%` |
| `NEST-D05-G06-S01` | 4x4 ft Polycarbonate Half-Sheet (1220 x 1220 x 6 mm) | `polycarbonate_6mm` | 6.0 | `cnc_router_1_4in_o_flute` | 6.35 | 2 | `27.6%` |

## Shop Planning Notes

- **`D02` Polycarbonate Splash Guards (`2× 1136 × 600 mm`):** Reconciling the stepped `D02` splash guard to Wave 19's `1136 mm` 3D span (`706 mm` tall rear + `430 mm` low front) lets both panels nest end-to-end on a single `2440 × 1220 mm` (`4×8 ft`) polycarbonate sheet with the full `12.0 mm` perimeter clamp margin (`2 × 1136 + 6.35 = 2278.35 mm <= 2416.0 mm` usable length), eliminating the extra second sheet previously required by the `1230 mm` panel.

## Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.sheet_nesting --check
```
