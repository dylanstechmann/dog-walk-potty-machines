"""Independent area checks for the level cradle footprint projections."""

import copy
import math
import unittest
from pathlib import Path

from dog_machines.cradle_fit import PAD_AREA_MM2, _pad_overlap, _top_rectangles, project_pads
from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import validate_test_rig_summary

ROOT = Path(__file__).resolve().parents[2]


def d02_solid_area(pad_x: float) -> float:
    """Integrate the upper half of a regular 24-gon and mirror across its centerline.

    In the D02 SCAD, both pad lanes (|y| = 120..180) fall inside a slot band
    (117.6..240.8). Across a 35 mm slat, only two 10.15 mm strips remain.
    """
    vertices = [(pad_x - 30 * math.cos(i * math.pi / 12), 30 * math.sin(i * math.pi / 12))
                for i in range(13)]
    area = 0.0
    for i in range(-14, 15):
        center = 65 + i * 38
        for lo, hi in ((center - 17.5, center - 7.35), (center + 7.35, center + 17.5)):
            if hi <= pad_x - 30 or lo >= pad_x + 30:
                continue
            for (x0, h0), (x1, h1) in zip(vertices, vertices[1:]):
                start, end = max(x0, lo), min(x1, hi)
                if end > start:
                    mid_height = h0 + (h1 - h0) * ((start + end) / 2 - x0) / (x1 - x0)
                    area += 2 * (end - start) * mid_height
    return area


class TestPadCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines" / "ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]

    def test_d02_drains_against_independent_chord_integral(self) -> None:
        preview = self.fits["d02"]["preview"]
        area = 12 * 30**2 * math.sin(math.pi / 12)
        self.assertAlmostEqual(PAD_AREA_MM2, area)
        values = preview["sweep_at_plane_pct"]
        self.assertEqual(values, values[::-1])
        for i in range(101):
            x = -274.5 + i * 6.79
            expected = 50 * (d02_solid_area(x - 180) + d02_solid_area(x + 180)) / area
            self.assertAlmostEqual(values[i], expected, delta=0.000051)
        center = preview["poses"]["center"]
        self.assertAlmostEqual(center["at_plane_pct"], 53.6618)
        for pad in center["pads"].values():
            self.assertEqual(pad["gap_mm"], 0)
            self.assertAlmostEqual(pad["at_plane_mm2"], d02_solid_area(65 + 180), places=4)
            self.assertGreater(pad["opening_mm2"], 1200)

    def test_each_footprint_partitions_at_every_step(self) -> None:
        for mid, fit in self.fits.items():
            preview = fit["preview"]
            slats = preview["slats_x_min_max_z_mm"]
            start, end = preview["travel_x_mm"]
            self.assertEqual(len(preview["sweep_at_plane_pct"]), 101)
            for i in range(101):
                x = round(start + i * (end - start) / 100, 3)
                result = project_pads(slats, preview["slat_top_rectangles_mm"], x)
                self.assertEqual(preview["sweep_at_plane_pct"][i], result["at_plane_pct"])
                self.assertEqual(len(result["pads"]), 4)
                for pad in result["pads"].values():
                    areas = [pad[key] for key in ("at_plane_mm2", "below_mm2", "opening_mm2")]
                    self.assertGreaterEqual(min(areas), 0)
                    self.assertAlmostEqual(sum(areas), PAD_AREA_MM2, delta=0.00016)
                    if pad["gap_mm"] > 0:
                        self.assertEqual(areas[0], 0, mid)
                if i in (10, 50, 90):
                    self.assertEqual(result, preview["poses"][{10: "rear", 50: "center", 90: "front"}[i]])

    def test_partial_opening_on_one_lateral_lane(self) -> None:
        # Synthetic cutout across the inner half of only the left pad lane.
        projected = project_pads(
            [[-220, 220, 10]], [[0, -250, 440, 120], [0, 150, 440, 250]], 0
        )
        for end in ("rear", "front"):
            self.assertAlmostEqual(projected["pads"][end + "_left"]["opening_mm2"], PAD_AREA_MM2 / 2, places=4)
            self.assertEqual(projected["pads"][end + "_right"]["opening_mm2"], 0)
        self.assertEqual(projected["at_plane_pct"], 75.0)

    def test_edge_touch_excluded_and_lower_slats_are_distinct(self) -> None:
        self.assertEqual(_pad_overlap(30, -100, 80, 100), 0)
        self.assertEqual(_pad_overlap(28, 28, 40, 40), 0)
        rects = [[0, -200, 420, 200]]
        slats = [[-211, 209, 100], [210, 630, 103]]
        self.assertEqual(project_pads(slats, rects, 0)["base_z_mm"], 100)
        shifted = project_pads(slats, rects, 1)
        self.assertEqual(shifted["base_z_mm"], 103)
        self.assertEqual(shifted["pads"]["rear_left"]["gap_mm"], 3)
        self.assertEqual(shifted["pads"]["rear_left"]["at_plane_mm2"], 0)
        self.assertGreater(shifted["pads"]["front_right"]["below_mm2"], 0)
        with self.assertRaises(SchemaValidationError):
            project_pads(slats, [[0, -200, 420, -100]], 1)

    def test_triangulation_independent_and_malformed_surfaces_rejected(self) -> None:
        a, b, c, d = (10, -30), (20, -30), (20, 30), (10, 30)
        for faces in ([(a, b, c), (a, c, d)], [(a, b, d), (b, c, d)]):
            self.assertEqual(_top_rectangles(faces, 10), [[0, -30, 10, 30]])
        for faces in ([(a, b, c)], [(a, b, c), (a, c, d), (a, b, c)]):
            with self.assertRaises(SchemaValidationError):
                _top_rectangles(faces, 10)

    def test_summary_rejects_modified_sweep(self) -> None:
        bad = copy.deepcopy(self.summary)
        bad["deck_fit_verification"]["d02"]["preview"]["sweep_at_plane_pct"][23] = 100.0
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(bad, ROOT)
