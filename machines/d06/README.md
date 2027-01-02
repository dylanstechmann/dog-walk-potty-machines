# D06 — Commercial Multi-Dog Washdown Tunnel

> **Honest Status Boundary:** `simulation_only: true` | `physical_operation_authorized: false` | `veterinary_or_animal_tested: false`. Concept study pending owner review.

- **Track / Tier:** Commercial Non-Home Benchmark / **Tier C**
- **Footprint:** `2100 × 940 × 1340 mm` (`1.97 m^2`, fails `760 mm` residential doorway)
- **Dog Fit:** Small (~8 kg), Medium (~22 kg), Large (~38 kg), and giant breeds up to `65 kg`
- **Architecture:** Heavy-duty stainless kennel/daycare washdown tunnel with bolted floor flanges, plumbed hot-water macerator drain, `120 CFM` exhaust, and empty-bay interlocked overhead UV-C hood. Included as the honest non-home Tier C baseline.
- **OpenSCAD Source:** `cad/machines/d06_commercial_tunnel.scad`
- **Godot Asset:** `godot/assets/models/d06.glb`

## Build manual, dual-rail harness & simulated interlocks

- **Build & Wiring Manual (`89` wires, `TB1`–`TB4`, `6` stages):** [`docs/D06_BUILD_AND_WIRING_MANUAL.md`](../../docs/D06_BUILD_AND_WIRING_MANUAL.md) · [`docs/manuals/d06_harness_diagram.svg`](../../docs/manuals/d06_harness_diagram.svg)
- **Commercial Unmanned Shop Checklist:** [`docs/D06_SHOP_CHECKLIST.md`](../../docs/D06_SHOP_CHECKLIST.md)
- **Safety Schematic & Sub-BOM (`22` electrical rows, `13` FMEA rows):** [`safety-wiring.json`](safety-wiring.json) · [`sub-bom.json`](sub-bom.json) · [`docs/schematics/d06_safety_schematic.svg`](../../docs/schematics/d06_safety_schematic.svg)

Press **6** then **H** in Godot to open the [twelve D06 fault cases](../../docs/SAFETY_HIL_VERIFICATION.md#reading-the-commercial-tunnel-traces) (or **6** then **B** for the 6-stage commercial Build Guide). Compare the [timing diagram](../../docs/manuals/d06_hil_timing_diagram.svg) with the [safety netlist](safety-wiring.json). `HIL-23`, `HIL-24`, and `HIL-30` try to restart the conveyor with its command stuck on—first after a pull cord, then after a pulled walk key, and then after a pull cord with `KCMD1`'s NC contact welded shut (`KCMD2` in series still holds `KWALK1` open). `HIL-33` verifies runtime External Device Monitoring (EDM) on `KCMD1:33-34` and `KCMD2:33-34` NO contacts, latching `LED1` and cutting `CONV_M` within 50 ms when a dormant `KCMD1` weld blocks its NO contact. `HIL-34` (`FMEA-D06-10`) verifies the `16.0 N·m` `24 V` spring-applied conveyor brake (`SPR_BRK`, stopping from `2.2 m/s` after `CONV_M:BRK_OUT` stays stuck closed at `cmd_off` until `PULL1` opens `KEST1`/`KWALK1`), `HIL-35` verifies paired `KSAFE1:52` NC status-wire `+24 V` short detection, and `HIL-36` verifies the `DIAL1` walk-speed zero-start guard when `WKEY1` is inserted with `DIAL1` turned up. In `HIL-20` and `HIL-22` the shutter view separates hood power from blade position. The modeled travel, brake grip, and EDM timings are unmeasured assumptions. Hardware remains unmeasured and the simulation does not evaluate UV shielding or exposure.
