"""Dimension-based comparisons independent of the D02 mesh slicing code."""

import copy
import unittest
from pathlib import Path

from dog_machines.guard_check import rod_contacts, side_rectangles
from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import validate_test_rig_summary

ROOT = Path(__file__).resolve().parents[2]


class TestGuardCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines/ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]
        cls.check = cls.fits["d02"]["guard_check"]

    def test_rod_section_and_guard_geometry(self) -> None:
        self.assertEqual([key for key, fit in self.fits.items() if "guard_check" in fit], ["d02"])
        self.assertEqual(self.check["rod"], {"start_mm": 148, "end_mm": 210, "width_mm": 12, "axis_mm": 17})
        self.assertEqual(self.check["height_band_mm"], [260 + 34 - 14 + 11, 260 + 46 + 24 + 23])
        self.assertEqual(self.check["side_rectangles_mm"], {
            "safety_guard": [[-479, -343, 590, -333], [-479, 333, 590, 343]],
            "frame": [[-194, -352, -166, -324], [-194, 324, -166, 352]],
        })

    def test_each_orientation_and_slot_against_independent_dimensions(self) -> None:
        cases = self.check["cases"]
        expected = {(sign, mode, width) for sign in (-1, 1) for mode in ("tip", "row") for width in (3, 3.5, 4)}
        self.assertEqual({(c["direction_y"], c["mode"], c["blade_mm"]) for c in cases}, expected)
        self.assertEqual(len(cases) * 87, self.check["placements"])
        self.assertEqual(self.check["placements"], 1044)
        for c in cases:
            sign, width = c["direction_y"], c["blade_mm"]
            anchor = 73 if c["mode"] == "row" else {3: 27, 3.5: 73, 4: 119}[width]
            hits = {"safety_guard": [], "frame": []}
            for i in range(87):
                # Center distance vs combined half-widths of the two rectangles.
                x = -467 + 38 * (i // 3) + sign * (width / 2 - 6)
                y = 179.2 * (i % 3 - 1) + sign * (179 - anchor)
                if abs(abs(y) - 338) <= 31 + 5 and abs(x + 25) <= 615 + 6:
                    hits["safety_guard"].append(i + 1)
                if abs(abs(y) - 338) <= 31 + 14 and abs(x + 180) <= 14 + 6:
                    hits["frame"].append(i + 1)
            self.assertEqual(c["slots_by_part"], hits)
        plus, minus = [c["slots_by_part"] for c in cases if c["mode"] == "tip" and c["blade_mm"] == 3]
        self.assertEqual(plus, {"safety_guard": list(range(3, 88, 3)), "frame": [27]})
        self.assertEqual(minus, {"safety_guard": list(range(1, 85, 3)), "frame": [22]})

    def test_closed_edges_and_guard_lip(self) -> None:
        rod = self.check["rod"]
        faces = {"safety_guard": [[-10.5, 183, 0, 193]]}
        self.assertEqual(rod_contacts(faces, rod, 0, 0, 0, "tip", 1), ["safety_guard"])
        self.assertEqual(rod_contacts(faces, rod, 0, -0.001, 0, "tip", 1), [])
        # The guard lip ends at 284 mm. A band including it needs a different section.
        with self.assertRaises(SchemaValidationError):
            side_rectangles(ROOT / "godot/assets/models/d02.glb", "safety_guard", -479, 609, 280, 353)

    def test_guard_result_drift_is_rejected(self) -> None:
        changed = copy.deepcopy(self.summary)
        changed["deck_fit_verification"]["d02"]["guard_check"]["cases"][0]["slots_by_part"]["frame"] = []
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(changed, ROOT)
