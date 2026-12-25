"""Three rigid gauge tips approaching the stationary slat tops."""

import copy
import unittest
from collections import Counter
from pathlib import Path

from dog_machines.gauge_approach import first_contact
from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import validate_test_rig_summary

ROOT = Path(__file__).resolve().parents[2]


class TestGaugeApproach(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines" / "ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]

    def test_d02_all_slots_preserve_the_shared_back_and_tip_spacing(self) -> None:
        preview = self.fits["d02"]["preview"]
        for i in range(-14, 15):
            for y in (-179.2, 0, 179.2):
                point = (65 + 38 * i, y, 260)
                for blade in (0, 1):
                    self.assertEqual(first_contact(preview, point, blade, False), (0, ()))
                self.assertEqual(first_contact(preview, point, 2, False), (12, (3.0,)))
                self.assertEqual(first_contact(preview, point, 2, True), (0, ()))

    def test_d02_closed_edges_and_three_different_limiting_tips(self) -> None:
        # The long tip is 92 mm behind the selected one. Its far edge is 9 mm
        # farther back. At +39.4 mm this edge just reaches the -61.6 mm slot wall.
        preview = self.fits["d02"]["preview"]
        for y, expected in [
            (-46, (6, (3.5,))), (39.4, (12, (3.0,))), (39.401, (0, ())), (52.6, (0, (4.0,))),
        ]:
            self.assertEqual(first_contact(preview, (65, y, 260), 2, False), expected)

    def test_lower_edge_changes_stop_and_simultaneous_contacts_survive(self) -> None:
        preview = {
            "slats_x_min_max_z_mm": [[-11.75, -1.75, 20], [1.75, 11.75, 18]],
            "slat_top_rectangles_mm": [[0, -200, 10, 200]],
        }
        # The 3 mm blade shares only the +X edge with the selected 3.5 mm blade.
        self.assertEqual(first_contact(preview, (0, 0, 20), 1, False), (4, (3.0,)))
        preview["slats_x_min_max_z_mm"][1][2] = 14
        self.assertEqual(first_contact(preview, (0, 0, 20), 1, False), (0, (3.0, 3.5)))
        preview["slats_x_min_max_z_mm"][1][2] = 40
        with self.assertRaises(SchemaValidationError):
            first_contact(preview, (0, 0, 20), 1, False)

    def test_summary_accounts_for_both_alignments_on_all_decks(self) -> None:
        for mode in ("tip", "row"):
            results = Counter()
            for fit in self.fits.values():
                for kind, rows in fit["gauge_approach"].items():
                    self.assertEqual([row["selected_mm"] for row in rows], [3, 3.5, 4])
                    for row in rows:
                        count = sum(v["count"] for v in row[mode])
                        self.assertEqual(count, fit["opening_screen"][kind]["count"])
                        for case in row[mode]:
                            height = case["above_mm"] if case["touching_blades_mm"] else None
                            results[height] += case["count"]
            self.assertEqual(results, {None: 238 if mode == "tip" else 325, 0: 28, 6: 92,
                                       12: 179 if mode == "tip" else 92})

    def test_approach_report_and_geometry_drift_rejected(self) -> None:
        bad = copy.deepcopy(self.summary)
        bad["deck_fit_verification"]["d02"]["gauge_approach"]["slots"][2]["tip"][0]["above_mm"] = 0
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(bad, ROOT)
        bad = copy.deepcopy(self.summary)
        bad["rig_cad_summary"]["gauge_geometry"]["blade_lengths_mm"][2] = 46
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(bad, ROOT)
