# Residential Home-Fit, Odor & Canine Safety Scorecard (`D01`–`D06`)

> **Honest Status Boundary:** Personal hobby and learning project developed with assistance from AI tools. All OpenSCAD models, doorway/footprint/mass gates, odor-containment assumptions, and Godot simulations are **concept studies pending owner review**.
>
> - `simulation_only: true` | `physical_operation_authorized: false` | `manufacturing_release: false` | `human_review_required: true` | `veterinary_or_animal_tested: false`
> - All safety interlock thresholds, acoustic estimates, and odor filtration rates are design assumptions and remain **`unmeasured`** on real hardware.

## 1. Executive Summary

- **Tier A (Home-Ready Concept — Simulation Only):** D01, D03, D05
- **Tier B (Conditional Home Fit — Explicit Trade-offs):** D02, D04
- **Tier C (Commercial / Non-Home Benchmark):** D06

## 2. Published Gate Rules (Zero Hidden Weights)

- **Doorway Pass:** Stowed minimum dimension `<= 760 mm` (30 in residential interior door) and middle dimension `<= 1980 mm`.
- **Deployed Floor Budget:** `<= 1.60 m^2` for residential Tier A/B.
- **Rollable Mass Cap:** `<= 80 kg` for Tier A residential machines.
- **Overhead Moving Mass Cap:** `<= 0.75 kg` for Tier A (`0.00 kg` preferred for canine head/back clearance).
- **Canine Acoustic Budget:** `<= 58 dBA` estimated operating level.
- **Odor Control Gate:** `high` (airtight waste seal + active negative-pressure carbon filtration) for Track 1 Tier A; `medium` or `high` (airtight mechanical trapdoor + charcoal vent) for Track 2 zero-electronics Tier A.

## 3. Track 1 — Automated Powered Home Concepts

| ID | Concept | Tier | Doorway (`d_min`) | Deployed Area | Mass | Overhead Moving | Noise | Odor Control | Dog Sizes | Notes / Flags |
|---|---|---|---|---:|---:|---:|---:|---|---|---|
| **D01** | Rear Potty-Dock Slat-Mill | **Tier A** | PASS (700 mm) | 1.06 m^2 | 72.8 kg | 0.00 kg | 51 dBA | high (45 CFM) | small, medium, large | wide_rubber_leveling_feet_and_rear_wall_tether |
| **D02** | Under-Deck Washdown Belt | **Tier B** | PASS (720 mm) | 0.99 m^2 | 95.2 kg | 0.00 kg | 53 dBA | high (55 CFM) | small, medium, large | antislip_leveling_feet_and_rear_wall_antitip_brackets; flags: mass_gt_80kg |
| **D03** | Wall-Mount Fold-Away | **Tier A** | PASS (660 mm) | 0.84 m^2 | 59.0 kg | 0.00 kg | 49 dBA | high (40 CFM) | small, medium | wall_stud_french_cleat_rails_with_pull_type_lift_springs |
| **D04** | Enclosed Carbon-Pod Booth | **Tier B** | PASS (750 mm) | 1.17 m^2 | 116.3 kg | 1.15 kg | 46 dBA | high (80 CFM) | small, medium, large | heavy_gravity_base_with_lockable_transport_casters; flags: mass_gt_80kg, overhead_moving_mass_gt_0.75kg |

## 4. Track 2 — Zero-Electronics Mechanical Home Concepts (`0 W`)

| ID | Concept | Tier | Doorway (`d_min`) | Deployed Area | Mass | Overhead Moving | Noise | Odor Control | Dog Sizes | Notes / Flags |
|---|---|---|---|---:|---:|---:|---:|---|---|---|
| **D05** | Passive Gravity-Slat Unit | **Tier A** | PASS (680 mm) | 1.01 m^2 | 56.6 kg | 0.00 kg | 42 dBA | medium (0 CFM) | small, medium, large | gravity_antislip_feet_and_floor_levelers |

## 5. Commercial Non-Home Benchmark (`Tier C`)

| ID | Concept | Tier | Doorway (`d_min`) | Deployed Area | Mass | Overhead Moving | Noise | Odor Control | Dog Sizes | Notes / Flags |
|---|---|---|---|---:|---:|---:|---:|---|---|---|
| **D06** | Commercial Washdown Tunnel | **Tier C** | FAIL (940 mm) | 1.97 m^2 | 197.6 kg | 4.20 kg | 64 dBA | high (120 CFM) | small, medium, large | bolted_commercial_floor_flanges; flags: doorway_width_gt_760mm, deployed_area_gt_1.60m2, mass_gt_80kg, overhead_moving_mass_gt_0.75kg, acoustic_gt_58dba, commercial_plumbing_required |

## 6. Verification Command

```bash
PYTHONPATH=src python3 -m dog_machines.home_fit --check
```
