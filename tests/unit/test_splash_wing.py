"""D03's splash wings: the drawings agree on them, and they hold a leaning dog."""

from __future__ import annotations

import math
import re
import unittest
from pathlib import Path

from dog_machines import splash_wing as wing
from dog_machines.cradle_fit import part_vertices
from dog_machines.dxf_packs import parse_dxf_geometry

REPO_ROOT = Path(__file__).resolve().parents[2]
PIN_X, PIN_Y = wing.HINGE_PIN_MM


def _text(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


class TestSplashWing(unittest.TestCase):
    def test_drawings_and_viewer_agree(self) -> None:
        scad = _text("cad/machines/d03_wallmount_foldaway.scad")
        numbers = {name: [float(v) for v in re.findall(r"-?[\d.]+", value)] for name, value in re.findall(r"^(\w+) = ([^;]+);", scad, re.MULTILINE)}
        self.assertEqual(tuple(numbers["WING_PIN"]), wing.HINGE_PIN_MM)
        self.assertEqual((numbers["WING_BOTTOM"][0], numbers["PANEL_Z"][1]), wing.WING_Z_MM)
        self.assertEqual(numbers["PANEL_X"][1] - PIN_X, wing.WING_MM)

        # The 3D model's wings start 1.5 mm ahead of the pins and are as long and as high as the bending model says.
        for side in (1.0, -1.0):
            points = [
                p for p in part_vertices(REPO_ROOT / "godot" / "assets" / "models" / "d03.glb", "safety_guard")
                if p[1] * side > 0.0 and p[0] > PIN_X + 1.0 and math.hypot(p[0] - PIN_X, abs(p[1]) - PIN_Y) > 3.6
            ]
            self.assertAlmostEqual(min(x for x, _, _ in points), PIN_X + 1.5, delta=0.01)
            self.assertAlmostEqual(max(x for x, _, _ in points), PIN_X + wing.WING_MM, delta=0.01)
            self.assertAlmostEqual(max(z for _, _, z in points), wing.WING_Z_MM[1], delta=0.01)
            self.assertAlmostEqual(min(z for x, _, z in points if x > PIN_X + 130.0), wing.WING_Z_MM[0], delta=0.01)

        # The plate is drawn about the panel's own centre, X = 12.5 mm on the machine.
        plate = parse_dxf_geometry(REPO_ROOT / "fabrication" / "d03" / "d03_splash_pane_and_wing.dxf")
        pin = PIN_X - 12.5
        upright = {round(x0 - pin, 2) for x0, y0, x1, y1 in plate.segments if abs(x0 - x1) < 1e-6 and abs(y0 - y1) > 400.0}
        self.assertEqual({x for x in upright if abs(x) < 50.0}, {-1.5, 1.5})
        for side in (-11.35, 11.35):
            near = [y0 for x0, y0, x1, _ in plate.segments if max(abs(x0 - pin - side), abs(x1 - pin - side)) < 2.3]
            for i in range(wing.HINGE_SCREWS):
                hole = [y for y in near if abs(y - (-220.0 + 60.0 * i)) < 3.0]
                self.assertAlmostEqual(max(hole) - min(hole), 4.5, delta=0.05)
        # On the machine the hinge's first screw is 15 mm above its lower end.
        self.assertEqual(-220.0 + sum(numbers["PANEL_Z"]) / 2.0, wing.HINGE_Z_MM[0] + 15.0)

        rig = _text("godot/scripts/machine_rig.gd")
        x, z = re.search(r"const D03_WING_PIN := Vector3\((-?[\d.]+), 0\.0, ([\d.]+)\)", rig).groups()
        self.assertEqual((float(x) * 1000.0, float(z) * 1000.0), wing.HINGE_PIN_MM)
        self.assertIn(f"const D03_WING_IN_DEG := [{wing.FIRST_IN_DEG}, {wing.SECOND_IN_DEG}]", rig)

    def test_bending_model_balances(self) -> None:
        """The stops' pushes have to turn the wing back about its hinge exactly as hard as the load turns it."""
        for along, up in ((50.0, 0.0), (250.0, 300.0), (500.0, 100.0)):
            for tubes in (True, False):
                most, pushes = wing.bend(100.0, along, up, tubes=tubes)
                self.assertAlmostEqual(sum(pushes) * (wing.WING_MM - 10.0) / (100.0 * along), 1.0, places=6)
                self.assertAlmostEqual(wing.bend(200.0, along, up, tubes=tubes)[0], 2.0 * most)
        # A load right on a stop goes straight into it.
        _, pushes = wing.bend(100.0, wing.WING_MM - 10.0, wing.STOPS_MM[1])
        self.assertAlmostEqual(pushes[1], 100.0, delta=2.0)

    def test_a_leaning_dog_hardly_bends_a_wing(self) -> None:
        most, pull = wing.lean()
        self.assertLess(most, 10.0)
        self.assertLess(pull * 1.5, wing.MAGNET_N)
        # Take away the upper stop or the edge tubes and the wing goes soft. That is why both are there.
        spots = [(wing.LEAN_N, wing.WING_MM * k / 10.0, wing.LEAN_HEIGHT_MM) for k in range(1, 10)]
        self.assertGreater(max(wing.bend(*spot, stops=wing.STOPS_MM[:1])[0] for spot in spots), 5.0 * most)
        self.assertGreater(max(wing.bend(*spot, tubes=False)[0] for spot in spots), 2.0 * most)

    def test_hinge_screws_and_post_bolts_by_hand(self) -> None:
        # Worst case: the shove lands on the hinge line, level with the wing's lower edge. Eight screws share it, and the end
        # screw also carries most of the turning, 210 mm from the middle of the row.
        middle = wing.HINGE_Z_MM[0] + 15.0 + 210.0 - wing.WING_Z_MM[0]
        spread = 2.0 * sum((30.0 + 60.0 * i) ** 2 for i in range(4))
        self.assertAlmostEqual(wing.hinge_screw_n(280.0), 280.0 / 8.0 + 280.0 * middle * 210.0 / spread)
        # The post levers on its slot's top edge: 316 mm above it, 61 mm below.
        self.assertAlmostEqual(wing.post_bolt_n(280.0), 280.0 * 316.0 / 61.0)

    def test_documents_print_the_worked_out_numbers(self) -> None:
        most, pull = wing.lean()
        self.assertIn(
            f"A {wing.LEAN_N:.0f} N lean bends a wing {most:.1f} mm at most and pulls {pull:.0f} N on its magnet",
            _text("docs/D03_BUILD_AND_WIRING_MANUAL.md"),
        )
        self.assertIn(
            f"the worst screw: {wing.hinge_screw_n():.0f} N in a {wing.SHOVE_N:.0f} N shove", _text("docs/D03_BENCH_PROTOTYPE.md")
        )
        readme = _text("README.md")
        for row in (
            f"| Most a wing bends when a {wing.MAX_DOG_KG:.0f} kg dog leans on it with {wing.LEAN_N:.0f} N | {most:.1f} mm |",
            f"| Most that lean pulls on the wing's {wing.MAGNET_N:.0f} N magnet | {pull:.0f} N |",
        ):
            self.assertIn(row, readme)


if __name__ == "__main__":
    unittest.main()
