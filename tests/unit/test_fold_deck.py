"""D03's lift springs and rubber buffers: they raise the deck, stop it softly, and match every drawing that shows them."""

from __future__ import annotations

import math
import re
import unittest
from pathlib import Path

from dog_machines import fold_deck, splash_wing
from dog_machines.cradle_fit import part_vertices
from dog_machines.dxf_packs import parse_dxf_geometry
from dog_machines.ledger import loads_strict_json

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestFoldDeck(unittest.TestCase):
    def test_springs_shorten_as_the_deck_rises(self) -> None:
        """A pulling spring lifts only if raising the deck shortens it. The lever arm is how fast it shortens."""
        for deg in range(0, 88):
            before, after = fold_deck.spring(deg)[0], fold_deck.spring(deg + 0.01)[0]
            arm_mm = (before - after) / math.radians(0.01)
            with self.subTest(deg=deg):
                self.assertGreater(arm_mm, 50.0)
                self.assertAlmostEqual(arm_mm, fold_deck.spring(deg + 0.005)[2] * 1000.0, places=2)

    def test_springs_stay_inside_their_stroke(self) -> None:
        lengths = [fold_deck.spring(deg)[0] for deg in range(89)]
        self.assertGreater(min(lengths), fold_deck.SPRING_CLOSED_MM + 4.0)
        self.assertLess(max(lengths), fold_deck.SPRING_CLOSED_MM + fold_deck.SPRING_STROKE_MM - 4.0)
        # Force from the spring's own data: 300 N pulled in, 25% more at full stroke
        self.assertAlmostEqual(fold_deck.spring(0.0)[1], 300.0 * (1.0 + 0.25 * (max(lengths) - 324.0) / 200.0))

    def test_deck_lifts_itself_at_a_safe_speed(self) -> None:
        self.assertTrue(all(fold_deck.lift_nm(deg) > 10.0 for deg in range(89)))
        seconds, top = fold_deck.free_fold()
        self.assertTrue(5.0 < seconds < 12.0 and top <= 45.0, (seconds, top))
        # It is fastest as it reaches the upright stop, as the manual warns.
        deg = deg_s = 0.0
        speeds = []
        while deg < fold_deck.FULL_FOLD_DEG:
            deg, deg_s = fold_deck.step(deg, deg_s, 0.001)
            speeds.append(deg_s)
        self.assertEqual(max(speeds), speeds[-2])
        # An adult can push it back down with one hand.
        self.assertLess(fold_deck.push_down_n(), 100.0)

    def test_one_failed_spring_lets_the_deck_sink_slowly(self) -> None:
        holds = fold_deck.one_spring_holds_from_deg()
        self.assertLess(holds, 60)
        self.assertGreater(fold_deck.lift_nm(88.0, springs=1), 0.0)
        for deg in range(holds):
            sink = -fold_deck.lift_nm(deg, springs=1) / (fold_deck.drag_nms(deg) / 2.0)
            self.assertLess(math.degrees(sink), 45.0)

    def test_an_ordinary_strut_there_would_hold_the_deck_down(self) -> None:
        """The first design had 220 N struts that push. Pushing reverses the torque, so gravity and strut act together."""
        _, pull, arm = fold_deck.spring(0.0)
        self.assertLess(fold_deck.lift_nm(0.0) - 2.0 * fold_deck.SPRINGS * pull * arm, -100.0)

    def test_pins_match_the_3d_model_the_cut_plate_and_the_simulator(self) -> None:
        scad = (REPO_ROOT / "cad" / "machines" / "d03_wallmount_foldaway.scad").read_text(encoding="utf-8")
        for name, point in (
            ("HINGE", fold_deck.HINGE_MM), ("SPRING_CABINET", fold_deck.CABINET_PIN_MM), ("SPRING_DECK", fold_deck.DECK_PIN_MM),
        ):
            x, z = re.search(rf"^{name} = \[(-?\d+), (-?\d+)\];", scad, re.MULTILINE).groups()
            self.assertEqual((float(x), float(z)), point)

        plate = parse_dxf_geometry(REPO_ROOT / "fabrication" / "d03" / "d03_fold_deck_side_rail.dxf")
        # The plate is drawn about its own centre, which sits at X = 277, Z = 152 mm on the machine.
        ends = [(x + 277.0, z + 152.0) for x0, z0, x1, z1 in plate.segments for x, z in ((x0, z0), (x1, z1))]
        for pin, radius in ((fold_deck.HINGE_MM, 6.0), (fold_deck.DECK_PIN_MM, 4.2)):
            edge = [math.dist(p, pin) for p in ends if math.dist(p, pin) < 15.0]
            self.assertGreater(len(edge), 8, pin)
            self.assertTrue(all(abs(r - radius) < 0.05 for r in edge), (pin, edge[:4]))

        rig = (REPO_ROOT / "godot" / "scripts" / "machine_rig.gd").read_text(encoding="utf-8")
        cabinet, deck = re.findall(r"var p_(?:cab|deck)\b.*Vector3\((-?[\d.]+), (-?[\d.]+), sz\)", rig)
        self.assertEqual(tuple(float(v) * 1000.0 for v in cabinet), fold_deck.CABINET_PIN_MM)
        for value, pin, hinge in zip(deck, fold_deck.DECK_PIN_MM, fold_deck.HINGE_MM, strict=True):
            self.assertAlmostEqual(float(value) * 1000.0, pin - hinge)

    def test_folded_depth_is_what_the_3d_model_shows(self) -> None:
        """Only the cabinet is 280 mm deep. The potty dock and the folded deck stick out further."""
        glb = REPO_ROOT / "godot" / "assets" / "models" / "d03.glb"
        (hx, hz), turn = fold_deck.HINGE_MM, math.radians(fold_deck.FULL_FOLD_DEG)
        fixed = [x for x, _, _ in part_vertices(glb, "frame")]
        deck = [hx + (x - hx) * math.cos(turn) - (z - hz) * math.sin(turn) for x, _, z in part_vertices(glb, "belt")]
        depth = max(fixed + deck) - min(fixed)
        self.assertAlmostEqual(depth, fold_deck.folded_depth_mm(), delta=0.5)
        machine = REPO_ROOT / "machines" / "d03"
        size = loads_strict_json(machine / "profile.json")["dimensions"]
        self.assertAlmostEqual(size["stowed_footprint_mm"][0], depth, delta=0.5)
        self.assertEqual(size["stowed_footprint_mm"][1:], size["deployed_footprint_mm"][1:])
        said = {
            "README.md": f"Folded, D03 reaches {depth:.0f} mm from the wall",
            "machines/d03/README.md": f"Folded `{depth:.0f} ×",
            "machines/d03/profile.json": f"to {depth:.0f} mm deep",
            "machines/d03/sub-bom.json": f"Folds to {depth:.0f} mm from the wall",
            "docs/D02_D05_ENGINEERING_PACKS.md": f"folds to `{depth:.0f} mm` from the wall",
            "docs/D03_BUILD_AND_WIRING_MANUAL.md": f"reach {depth:.0f} mm from the wall",
            "docs/D03_BENCH_PROTOTYPE.md": f"{depth:.0f} mm over the deck's feet",
            "godot/scripts/cycle_controller.gd": f"280 mm cabinet / {depth:.0f} mm base",
        }
        for name, claim in said.items():
            self.assertIn(claim, (REPO_ROOT / name).read_text(encoding="utf-8"), name)

        # The gap check uses the hood and the edge tubes as drawn. The wing that swings in second stands in front.
        stacks = loads_strict_json(machine / "bench-prototype-pack.json")["tolerance_stackups"]
        parts = {part["name"]: part["nominal_mm"] for stack in stacks if stack["stack_id"] == "TS-D03-06" for part in stack["contributors"]}
        rear = min(
            hx + (x - hx) * math.cos(turn) - (z - hz) * math.sin(turn) for x, y, z in part_vertices(glb, "belt") if abs(y) < 283.0
        )
        self.assertAlmostEqual(parts["folded_deck_rear_edge"], rear - min(fixed), delta=0.1)
        px, py = splash_wing.HINGE_PIN_MM
        front = px + max(abs(y) for x, y, z in part_vertices(glb, "safety_guard") if x > px + 50.0 and z < 230.0) - py
        self.assertAlmostEqual(parts["stowed_wing_front_face"], front - min(fixed), delta=0.1)

        # A wing that is still out blocks the deck, so both documents say to swing the wings in first.
        self.assertIn("Swing both splash wings in, unlatch the deck", (REPO_ROOT / "docs" / "D03_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8"))
        self.assertIn("Swing both wings in before you unlatch the deck", (REPO_ROOT / "README.md").read_text(encoding="utf-8"))

    def test_buffers_stop_the_deck_inside_their_rating(self) -> None:
        scad = (REPO_ROOT / "cad" / "machines" / "d03_wallmount_foldaway.scad").read_text(encoding="utf-8")
        x, z = fold_deck.BUFFER_MM
        self.assertIn(f"\nBUFFER = [{x:g}, {z:g}];", scad)
        self.assertIn(f"\nFOLD_DEG = {fold_deck.FULL_FOLD_DEG:g};", scad)

        squeeze, push = fold_deck.landing()
        self.assertAlmostEqual(push, fold_deck.BUFFER_N_MM * squeeze)
        # The rubber takes up the deck's energy of motion. The lift springs still push, so it gives a little more than that.
        kg, rate = fold_deck.deck_kg(), math.radians(fold_deck.free_fold()[1])
        energy = 0.5 * kg * (fold_deck.DECK_CENTRE_M**2 + fold_deck.DECK_LENGTH_M**2 / 12.0) * rate**2
        rubber = math.sqrt(2.0 * energy / (fold_deck.BUFFERS * fold_deck.BUFFER_N_MM * 1000.0)) * 1000.0
        self.assertTrue(rubber < squeeze < 1.1 * rubber, (rubber, squeeze))
        # Even twice as fast and with one buffer gone, it stays inside the maker's limits.
        for speed, buffers in ((1.0, 2), (2.0, 2), (2.0, 1)):
            with self.subTest(speed=speed, buffers=buffers):
                squeeze, push = fold_deck.landing(speed, buffers)
                self.assertTrue(squeeze < fold_deck.BUFFER_MAX_MM and push < fold_deck.BUFFER_MAX_N, (squeeze, push))

    def test_documents_print_the_worked_out_numbers(self) -> None:
        pack = loads_strict_json(REPO_ROOT / "machines" / "d03" / "bench-prototype-pack.json")
        drive = pack["drive_and_safety_screening"]
        lift, weight = fold_deck.springs_nm(0.0), fold_deck.weight_nm(0.0)
        self.assertEqual(drive["hinged_deck_gravity_torque_nm"], round(weight, 2))
        self.assertEqual(drive["twin_gas_strut_assist_torque_nm"], round(lift, 2))
        # Each spring is held by one stud at each end, so a stud carries that spring's whole pull.
        stud = next(joint for joint in pack["fastener_joints"] if joint["joint_id"] == "FJ-D03-03")
        self.assertEqual((stud["qty"], stud["per_bolt_load_n"]), (2 * fold_deck.SPRINGS, round(fold_deck.spring(0.0)[1], 1)))
        pullout = f"{drive['wall_stud_pullout_sf']}x"
        manual = (REPO_ROOT / "docs" / "D03_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
        for claim in (
            f"lift with {lift:.1f} N*m against the deck's {weight:.1f} N*m", f"({fold_deck.free_fold()[1]:.1f} deg/s simulated peak)",
            f"about {fold_deck.push_down_n():.0f} N at most", f"({pullout} pullout SF)", f"should give about {fold_deck.landing()[0]:.1f} mm",
        ):
            self.assertIn(claim, manual)
        bench = (REPO_ROOT / "docs" / "D03_BENCH_PROTOTYPE.md").read_text(encoding="utf-8")
        self.assertIn("just before two rubber buffers stop it upright", bench)
        seconds, top = fold_deck.free_fold()
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        for row in (
            f"| Lift from the two springs, deck flat | {lift:.1f} N·m |", f"| Weight of the deck, about its hinge | {weight:.1f} N·m |",
            f"| Time to fold itself once unlatched | {seconds:.1f} s |", f"| Top speed while folding (limit 45°/s) | {top:.1f}°/s |",
            f"| Most force needed to push it down again | {fold_deck.push_down_n():.0f} N |",
            f"| Wall bolts, times the calculated load | {drive['wall_stud_pullout_sf']} |",
            f"| Squeeze of the rubber buffers as it lands (limit {fold_deck.BUFFER_MAX_MM} mm) | {fold_deck.landing()[0]:.1f} mm |",
            f"| The same at twice the speed, on one buffer | {fold_deck.landing(2.0, 1)[0]:.1f} mm |",
        ):
            self.assertIn(row, readme)
        self.assertIn(f"{pullout} Pullout SF", (REPO_ROOT / "docs" / "manuals" / "d03_harness_diagram.svg").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
