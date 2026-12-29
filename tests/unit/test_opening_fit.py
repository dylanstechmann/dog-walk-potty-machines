"""Independent CTP-02 geometry and summary checks."""

import copy
import unittest
from pathlib import Path

from dog_machines.ledger import loads_strict_json
from dog_machines.opening_fit import BLADES_MM, blade_relation, opening_screen, slot_rectangles
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import validate_test_rig_summary

ROOT = Path(__file__).resolve().parents[2]


class TestOpeningFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines" / "ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]

    def test_all_decks_use_individual_limits_and_classify_every_blade(self) -> None:
        results = {"clear": 0, "touch": 0, "overlap": 0}
        for mid, n in zip(sorted(self.fits), (17, 28, 13, 17, 17), strict=True):
            screen = self.fits[mid]["opening_screen"]
            limit = 3.0 if mid == "d02" else 3.5
            gap = 3.1 if mid == "d03" else limit
            self.assertEqual(screen["slat_gap_limit_mm"], limit)
            self.assertEqual(screen["max_gap_width_mm"], gap)
            self.assertEqual(screen["gaps_above_limit"], 0)
            self.assertEqual(screen["gaps"]["count"], n)
            self.assertEqual(screen["slots"]["count"], 87 if mid == "d02" else 0)
            self.assertIs(screen["probe_access_verified"], False)
            for kind in ("gaps", "slots"):
                group = screen[kind]
                for blade, counts in zip(BLADES_MM, group["by_blade"], strict=True):
                    self.assertEqual(sum(counts.values()), group["count"])
                    self.assertEqual(counts["overlap"], n if kind == "gaps" and blade[0] > gap else 0)
                    self.assertEqual(counts["touch"], n if kind == "gaps" and blade[0] == gap else 0)
                    for key in results:
                        results[key] += counts[key]
        self.assertEqual(results, {"clear": 325, "touch": 79, "overlap": 133})

    def test_d02_slot_area_and_centers_match_drain_pattern(self) -> None:
        fit = self.fits["d02"]
        screen = fit["opening_screen"]
        slots = screen["slot_rectangles_mm"]
        self.assertEqual(len(slots), 3)
        self.assertEqual(screen["max_height_step_mm"], 0)
        for (x0, y0, x1, y1), lane in zip(slots, (-0.32, 0, 0.32), strict=True):
            self.assertAlmostEqual(x1 - x0, 35 * 0.42)
            self.assertAlmostEqual(y1 - y0, 560 * 0.22)
            self.assertAlmostEqual((x0 + x1) / 2, 17.5)
            self.assertAlmostEqual((y0 + y1) / 2, 560 * lane)
        rects = fit["preview"]["slat_top_rectangles_mm"] + slots
        self.assertAlmostEqual(sum((c - a) * (d - b) for a, b, c, d in rects), 35 * 560)

    def test_span_matters_and_equal_dimensions_have_no_allowance(self) -> None:
        blade = (4.0, 18.0)
        self.assertEqual(blade_relation(14.7, 17.999, blade), "overlap")
        self.assertEqual(blade_relation(14.7, 18, blade), "touch")
        self.assertEqual(blade_relation(4.0, 18, blade), "touch")
        self.assertEqual(blade_relation(4.0 - 1e-12, 40, blade), "touch")
        self.assertEqual(blade_relation(4.001, 18.001, blade), "clear")
        self.assertEqual(blade_relation(3.999, 18, blade), "overlap")

    def test_height_step_is_independent_of_horizontal_limit(self) -> None:
        preview = {
            "slats_x_min_max_z_mm": [[-10, 0, 4], [3, 13, 0], [16.001, 26.001, 1]],
            "slat_top_rectangles_mm": [[0, -20, 10, 20]],
        }
        result = opening_screen(preview, 40, 3)
        self.assertEqual(result["max_gap_width_mm"], 3.001)
        self.assertEqual(result["gaps_above_limit"], 1)
        self.assertEqual(result["max_height_step_mm"], 4)
        self.assertEqual(result["gaps"]["by_blade"][0], {"clear": 1, "touch": 1, "overlap": 0})
        preview["slats_x_min_max_z_mm"].reverse()
        with self.assertRaises(SchemaValidationError):
            opening_screen(preview, 40, 3)

    def test_slot_crossing_bands_and_unsupported_topologies(self) -> None:
        pieces = [[0, -20, 2, 20], [8, -20, 10, 20], [2, -20, 8, -10], [2, 10, 4, 20], [4, 10, 8, 20]]
        self.assertEqual(slot_rectangles(pieces, 10, 40), [[2, -10, 8, 10]])
        for bad in (pieces[1:], pieces[:-1], pieces + [pieces[0]], pieces[:-1] + [[4, 9, 8, 20]]):
            with self.assertRaises(SchemaValidationError):
                slot_rectangles(bad, 10, 40)

    def test_rejects_changed_screen_or_blades(self) -> None:
        for field, val in (("probe_access_verified", True), ("slat_gap_limit_mm", 14.7), ("slot_rectangles_mm", [])):
            bad = copy.deepcopy(self.summary)
            bad["deck_fit_verification"]["d02"]["opening_screen"][field] = val
            with self.assertRaises(SchemaValidationError):
                validate_test_rig_summary(bad, ROOT)
        bad = copy.deepcopy(self.summary)
        bad["rig_cad_summary"]["gauge_blades_mm"][2][1] = 1
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(bad, ROOT)
