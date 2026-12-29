# Canine Safety & Zero-Smell Odor Control Design Notes

> **Honest Status Boundary:** All safety interlocks, force limits, acoustic estimates, and odor capture numbers described here are **concept-level design targets (`unmeasured` on hardware)** in a personal hobby simulation (`simulation_only: true`, `veterinary_or_animal_tested: false`).

## 1. Key Physical Constraints Specific to Dogs

Unlike human infant changing stations, indoor dog walk-and-potty machines face distinct biomechanical and behavioral constraints:

1. **Walking vs. Relief Posture Separation:**
   - Dogs do not reliably urinate or defecate while trotting on a moving belt. Every concept strictly separates **walking** from **potty pause** (belt braked at `0.00 m/s`), either via a dedicated stationary rear relief dock (`D01`, `D03`, `D04`, `D05`) or by locking a micro-perforated drainage belt stationary before under-deck washdown (`D02`, `D06`).
   - Male leg-lifting requires side splash containment exceeding the dog's spray height (`splash_wall_height_mm >= leg_lift_spray_height_mm + 60 mm`), while squatting requires clear rear tail and stance room.
2. **Paw, Claw, and Tail Pinch Elimination:**
   - Slat spacing is capped at `<= 3.5 mm` (`D01`–`D05`) or `3.0 mm` (`D02`, `D06`) to avoid claw entrapment.
   - Front and rear drum rollers are shrouded by covered aprons, and home units prefer dog-paced curved slat-mills (`D01`, `D03`, `D04`, `D05`) so the dog sets its own pace and can stop instantly without being dragged off the rear.
   - No rigid neck-restraint clamps or closing overhead doors: even the semi-enclosed `D04` carbon booth uses a permanently open walk-in front portal and clear viewing windows so a dog can exit voluntarily at any moment.
3. **Zero Overhead Moving Mass on Tier A Home Units:**
   - `D01`, `D02`, `D03`, and `D05` keep `overhead_moving_mass_kg = 0.00 kg` by placing every scraper, rotary gate, wash manifold, and waste cassette strictly below the deck or inside a rear cabinet.
   - `D04` (`1.15 kg` overhead damper/fan assembly) and `D06` (`4.20 kg` overhead UV-C hood) honestly receive Tier B / Tier C flags for overhead mass.
4. **Hardware-Style Occupancy Interlock (Modeled in Godot):**
   - Rotating waste gates, under-deck scrapers, belt wash indexing, and spray/UV manifolds are strictly interlocked against dog occupancy (`occupancy_interlock_required: true`). In the Godot simulator, enabling **Occupancy Override** proves that requesting or continuing `WASTE_CAPTURE` or `WASH_AND_DRY` immediately halts moving waste/wash actuators (`interlock_blocked = true`).
   - On `D01`–`D04`, the loads get power back only after the deck has been clear for one second. The delay covers a dog that hops or a pad that flickers. The controller then waits ten seconds more before it starts a wash, and starts one only after a visit. The verification guide explains [the delay](SAFETY_HIL_VERIFICATION.md#when-a-relay-closes-again), [the wash](SAFETY_HIL_VERIFICATION.md#what-starts-a-wash) and the open design gaps.
   - After an E-stop or a power cut, `D01`–`D04` and `D06` stay off until a person presses the reset button and lets it go. `D06` needs a second press once the tunnel is clear.
   - Folding the `D03` deck cuts power to its gate and mist rinse. Lowering it needs no reset and starts nothing.
   - The motor belts on `D02` and `D06` run under a dog only while a walk key, clipped to its harness, is in the machine. Pulling the key stops the belt.

## 2. Multi-Layer Indoor Odor Containment Strategy

Preventing indoor dog-potty odor requires stopping vapor escape at four layers rather than relying on air fresheners:

1. **Rapid Solid/Liquid Separation:** Urine drains immediately through slotted grates or micro-perforated slats onto a sloped hydrophobic pan into a sealed bottle or P-trap so ammonia-forming pools do not evaporate in open room air.
2. **Airtight Mechanical Waste Seal:** Solids drop past a silicone-gasketed rotary drum trapdoor (`D01`, `D03`, `D04`, `D05`) or under-deck scraper (`D02`) into a sealed twist-bagger or charcoal-lined hopper.
3. **Continuous Negative-Pressure Activated-Carbon Airflow:** Automated concepts (`D01`–`D04`, `D06`) pull `40–120 CFM` inward across the relief zone and sump through a pre-filter + `1.2–3.2 kg` activated-carbon bed so volatile odors travel *into* the filter instead of diffusing into the room.
4. **Quiet Acoustics (`<= 58 dBA` Tier A Budget):** Low-RPM centrifugal blowers and smooth bearing slat-mills target indoor noise levels dogs tolerate without avoidance (`42 dBA` on passive `D05` up to `53 dBA` on `D02`).
