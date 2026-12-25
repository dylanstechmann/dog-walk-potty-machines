"""Independent dimensional checks for D02 vertical tip sweeps."""

import copy
import math
import unittest
from collections import Counter
from pathlib import Path

from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.slot_depth import depth_stop, tip_peak
from dog_machines.test_rig import validate_test_rig_summary

ROOT = Path(__file__).resolve().parents[2]


def roller_depth(distance: float) -> float:
    # D02 uses a 36 mm roller with 24 facets and an axis 43 mm below the deck.
    # Interpolate on its upper profile at the tip edge closest to the axis.
    pts = [(round(36 * math.sin(i * math.pi / 12), 3), round(36 * math.cos(i * math.pi / 12), 3))
           for i in range(7)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        if x0 <= distance <= x1:
            return 43 - (z0 + (z1 - z0) * (distance - x0) / (x1 - x0))
    raise ValueError(distance)


class TestSlotDepth(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines" / "ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]
        cls.depth = cls.fits["d02"]["slot_depth"]

    def test_all_slot_stops_against_roller_facets_and_crossbar_extents(self) -> None:
        self.assertEqual([mid for mid, f in self.fits.items() if "slot_depth" in f], ["d02"])
        self.assertEqual(self.depth["slat_thickness_mm"], 14)
        ids = self.depth["profile_by_slot"]
        self.assertEqual(len(ids), 87)
        counts = Counter()
        for n, idx in enumerate(ids):
            x = -467 + 38 * (n // 3)
            for mode, cases in self.depth["profiles"][idx].items():
                self.assertEqual(len(cases), 3)
                for i, case in enumerate(cases):
                    blade = (3, 3.5, 4)[i]
                    # The 3 mm blade extends to the common back, offset by half
                    # the selected thickness. Both ends can graze a crossbar.
                    far = x + blade / 2
                    near = far - 3
                    depth, part, limiter = 14, None, 3
                    if mode == "tip" and blade == 4:
                        depth, part = -12, "slat"
                    elif mode == "tip" and blade == 3:
                        depth, part, limiter = 12, "slat", 4
                    elif blade > 3 and (far >= -429 and near <= -411 or far >= 541 and near <= 559):
                        depth, part = 18 - 6 * i, "frame"
                    elif blade > 3 and x in (-467, 597):
                        distance = near + 494 if x == -467 else 624 - far
                        depth, part = roller_depth(distance) - 6 * i, "belt"
                    self.assertAlmostEqual(case["depth_mm"], depth, delta=0.00051, msg=(n, mode, blade))
                    counts[part] += 1
                    if part is None:
                        self.assertEqual(case["contacts"], [])
                    else:
                        self.assertEqual(len(case["contacts"]), 1)
                        hit = case["contacts"][0]
                        self.assertEqual((hit["surface"], hit["blade_mm"]), (part, limiter))
                        self.assertAlmostEqual(hit["surface_depth_mm"], 0 if part == "slat" else depth + 6 * i,
                                               delta=0.00051)
        self.assertEqual(counts, {None: 312, "slat": 174, "belt": 18, "frame": 18})

    def test_tip_clip_finds_partial_slope_edge_and_vertical_face(self) -> None:
        slope = ((0, 0, 0), (8, 0, 8), (0, 8, 0))
        self.assertEqual(tip_peak(slope, 1, 3, 1, 2), 3)
        self.assertEqual(tip_peak(slope, 6, 7, 2, 4), 6)
        self.assertIsNone(tip_peak(slope, 6, 7, 2.001, 4))
        vertical = ((0, 0, 0), (0, 5, 10), (0, 10, 0))
        self.assertEqual(tip_peak(vertical, 0, 1, 2, 4), 8)

    def test_exact_stop_ties_and_obstructed_start(self) -> None:
        def face(y, z):
            return ((0, y, z), (1, y, z), (1, y + 1, z))

        faces = [("frame", face(-46, 74)), ("belt", face(0, 80))]
        case = depth_stop(faces, (0, 0, 100), 2, True, 14)
        self.assertEqual(case["depth_mm"], 14)
        self.assertEqual([hit["blade_mm"] for hit in case["contacts"]], [3, 3.5])
        with self.assertRaises(SchemaValidationError):
            depth_stop([("frame", face(0, 130))], (0, 0, 100), 2, True, 14)

    def test_rejects_slot_remap_or_unrecorded_contact(self) -> None:
        for remap in (True, False):
            changed = copy.deepcopy(self.summary)
            depth = changed["deck_fit_verification"]["d02"]["slot_depth"]
            if remap:
                depth["profile_by_slot"][0] = depth["profile_by_slot"][43]
            else:
                depth["profiles"][0]["row"][2]["contacts"] = []
            with self.assertRaises(SchemaValidationError):
                validate_test_rig_summary(changed, ROOT)
