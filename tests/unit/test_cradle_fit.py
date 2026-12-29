"""Regression checks for residential CTP fixture assignments and empty cradle previews."""

from __future__ import annotations

import copy
import tempfile
import unittest
from pathlib import Path

from dog_machines.cradle_fit import belt_preview
from dog_machines.ledger import loads_strict_json
from dog_machines.schemas import SchemaValidationError
from dog_machines.test_rig import protocol_fixtures, validate_test_rig_summary

ROOT = Path(__file__).resolve().parents[2]


class TestCradleFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = loads_strict_json(ROOT / "machines" / "ctp-test-rig-summary.json")
        cls.fits = cls.summary["deck_fit_verification"]
        cls.matrix = cls.summary["ctp_protocol_matrix"]

    def test_nominal_footprint_and_proof_capacity_are_independent(self) -> None:
        self.assertEqual(set(self.fits), {"d01", "d02", "d03", "d04", "d05"})
        for mid, target in zip(sorted(self.fits), [67.5, 67.5, 39.0, 72.0, 67.5]):
            with self.subTest(machine=mid):
                fit = self.fits[mid]
                self.assertIs(fit["fit_pass"], True)
                self.assertEqual(fit["proof_target_kg"], target)
                self.assertEqual(fit["proof_margin_kg"], 75.0 - target)
                self.assertIs(fit["proof_within_capacity"], True)
                self.assertIs(fit["timer_clamp_fit"], True)
                self.assertIs(fit["preview"]["contact_verified"], False)
        self.assertEqual(self.fits["d03"]["preview"]["slat_span_mm"], 530.3)
        self.assertEqual(self.fits["d03"]["usable_deck_length_mm"], 1000)

    def test_cradle_poses_follow_slat_heights(self) -> None:
        for mid, fit in self.fits.items():
            preview = fit["preview"]
            poses = preview["poses"]
            self.assertEqual(list(poses), ["rear", "center", "front"])
            slats = preview["slats_x_min_max_z_mm"]
            for name, pose in poses.items():
                with self.subTest(machine=mid, pose=name):
                    x = pose["center_x_mm"]
                    self.assertGreater(x - 210, slats[0][0])
                    self.assertLess(x + 210, slats[-1][1])
                    self.assertEqual(pose["front_gap_mm"], 0.0)
                    if mid == "d02":
                        self.assertEqual(pose["base_z_mm"], 260.0)
                        self.assertEqual(pose["rear_gap_mm"], 0.0)
                    else:
                        self.assertGreater(pose["rear_gap_mm"], 0)
                        self.assertAlmostEqual(pose["base_z_mm"] - pose["rear_gap_mm"], slats[0][2])
        # D03 frontmost slat center is 6.5 pitches ahead of the belt center.
        rise = 16 * ((6.5 * 38.1 - 0.05 * 608) / (0.45 * 608)) ** 2
        self.assertAlmostEqual(self.fits["d03"]["preview"]["poses"]["front"]["rear_gap_mm"], rise, places=3)

    def test_readme_quotes_the_current_d03_cradle_figures(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        preview = self.fits["d03"]["preview"]
        rear, front = (preview["poses"][name] for name in ("rear", "front"))
        areas = [
            100.0 * sum(pad[key] for pad in front["pads"].values()) / (4.0 * preview["pad_area_mm2"])
            for key in ("at_plane_mm2", "below_mm2", "opening_mm2")
        ]
        for claim in (
            f"a {preview['slat_span_mm']:.1f} mm upper slat span", f"from {rear['rear_gap_mm']:.2f} to {front['rear_gap_mm']:.2f} mm",
            f"a {front['rear_gap_mm']:.2f} mm projected rear gap", f"sit {front['rear_gap_mm']:.2f} mm above the nearest slats",
            f"{areas[0]:.2f}% of the area is at the cradle plane, {areas[1]:.2f}% is over lower slats and {areas[2]:.2f}% is over openings",
        ):
            self.assertIn(claim, readme)

    def test_all_thirty_assignments_match_shop_checklists_and_blank_templates(self) -> None:
        self.assertEqual(len(self.matrix), 6)
        for mid in self.fits:
            manual = loads_strict_json(ROOT / "machines" / mid / "build-manual.json")
            intake = loads_strict_json(ROOT / "bench_logs" / f"{mid}_ctp_template.json")
            for row, shop, proto in zip(self.matrix, manual["shop_checklist"], intake["protocols"], strict=True):
                assignment = row["by_machine"][mid]
                self.assertEqual(row["test_id"], shop["test_id"])
                self.assertEqual(row[mid + "_criteria"], proto["target_criteria"])
                self.assertEqual(assignment["rig_fixtures"], shop["rig_fixtures"])
                self.assertEqual(assignment.get("fixture_blocker"), shop.get("fixture_blocker"))
                self.assertEqual(assignment["metrics"], [
                    {k: m[k] for k in ("metric_id", "kind", "limit", "unit")} for m in proto["metrics"]
                ])
                self.assertEqual(row["hardware_status"], "unmeasured")
                self.assertEqual(row["bench_measurements"], [])
        self.assertIn("pedal_abuse_load_adapter", self.matrix[0]["by_machine"]["d05"]["rig_fixtures"])
        self.assertNotIn("pedal_abuse_load_adapter", self.matrix[0]["by_machine"]["d01"]["rig_fixtures"])
        d04_proof = self.matrix[-1]["by_machine"]["d04"]
        self.assertEqual(d04_proof["rig_fixtures"], ["occupancy_dummy_ballast_cradle"])
        self.assertNotIn("fixture_blocker", d04_proof)

    def test_proof_rule_checks_unrounded_limit_and_units(self) -> None:
        proof = copy.deepcopy(self.matrix[-1]["by_machine"]["d02"])
        proof["test_id"] = "CTP-06"
        metric = next(m for m in proof["metrics"] if m["metric_id"] == "static_proof_mass_kg")
        self.assertEqual(protocol_fixtures("d02", proof)["rig_fixtures"], ["occupancy_dummy_ballast_cradle"])
        metric["limit"] = 75.01
        self.assertIn("0.01 kg", protocol_fixtures("d02", proof)["fixture_blocker"])
        for key, value in [("unit", "g"), ("kind", "max"), ("limit", True), ("limit", 0), ("limit", float("nan"))]:
            with self.subTest(key=key), self.assertRaises(SchemaValidationError):
                metric[key] = value
                try:
                    protocol_fixtures("d02", proof)
                finally:
                    metric.update(unit="kg", kind="min", limit=67.5)

    def test_rejects_mismatched_or_truncated_mesh(self) -> None:
        path = ROOT / "godot" / "assets" / "models" / "d03.glb"
        with self.assertRaises(SchemaValidationError):
            belt_preview(path, 190, 580)
        with tempfile.TemporaryDirectory() as tmp:
            short = Path(tmp) / "short.glb"
            short.write_bytes(path.read_bytes()[:-12])
            with self.assertRaises(SchemaValidationError):
                belt_preview(short, 190, 480)

    def test_rejects_overwritten_capacity_and_false_contact_claims(self) -> None:
        for field, value in (("proof_within_capacity", False), ("proof_margin_kg", 0), ("proof_within_capacity", 1)):
            bad = copy.deepcopy(self.summary)
            bad["deck_fit_verification"]["d04"][field] = value
            with self.subTest(field=field), self.assertRaises(SchemaValidationError):
                validate_test_rig_summary(bad, ROOT)
        bad = copy.deepcopy(self.summary)
        bad["deck_fit_verification"]["d03"]["preview"]["contact_verified"] = True
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(bad, ROOT)
        bad = copy.deepcopy(self.summary)
        bad["rig_cad_summary"]["max_ballast_proof_mass_kg"] = 67.5
        with self.assertRaises(SchemaValidationError):
            validate_test_rig_summary(bad, ROOT)
