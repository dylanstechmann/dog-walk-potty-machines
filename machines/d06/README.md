# D06 — Commercial Multi-Dog Washdown Tunnel

> **Honest Status Boundary:** `simulation_only: true` | `physical_operation_authorized: false` | `veterinary_or_animal_tested: false`. Concept study pending owner review.

- **Track / Tier:** Commercial Non-Home Benchmark / **Tier C**
- **Footprint:** `2100 × 940 × 1340 mm` (`1.97 m^2`, fails `760 mm` residential doorway)
- **Dog Fit:** Small (~8 kg), Medium (~22 kg), Large (~38 kg), and giant breeds up to `65 kg`
- **Architecture:** Heavy-duty stainless kennel/daycare washdown tunnel with bolted floor flanges, plumbed hot-water macerator drain, `120 CFM` exhaust, and empty-bay interlocked overhead UV-C hood. Included as the honest non-home Tier C baseline.
- **OpenSCAD Source:** `cad/machines/d06_commercial_tunnel.scad`
- **Godot Asset:** `godot/assets/models/d06.glb`

## Inspect the simulated interlocks

Press **6** then **H** in Godot to open the [seven D06 fault cases](../../docs/SAFETY_HIL_VERIFICATION.md#reading-the-commercial-tunnel-traces). Compare the [timing diagram](../../docs/manuals/d06_hil_timing_diagram.svg) with the [safety netlist](safety-wiring.json). HIL-23 and HIL-24 try to restart the conveyor with its command stuck on, first after a pull cord and then after a pulled walk key. In HIL-20 and HIL-22 the shutter view separates hood power from blade position. The modeled travel time is an assumption. Hardware remains unmeasured and the simulation does not evaluate UV shielding or exposure.
