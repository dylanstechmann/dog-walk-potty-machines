"""OpenSCAD compilation, floor-contact, separation, deck-fit & fail-closed tests for CTP-01..06 test rig."""

from __future__ import annotations

import copy
import re
import struct
import tempfile
import unittest
from pathlib import Path

from dog_machines.bench_intake import validate_tracked_intake_templates
from dog_machines.cradle_fit import PAD, PAD_X_MM, PAD_Y_MM
from dog_machines.gauge_approach import CENTERS_X, LENGTHS, SHOULDER_Y
from dog_machines.ledger import validate_all_profiles
from dog_machines.opening_fit import BLADES_MM
from dog_machines.stl_to_glb import parse_binary_stl
from dog_machines.schemas import CTP_TEST_RIG_SCHEMA, SchemaValidationError
from dog_machines.test_rig import (
    RIG_PART_NAMES,
    compile_ctp_test_rig,
    export_scad_rig_part,
    validate_ctp_test_rig,
    validate_test_rig_summary,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestCtpTestRig(unittest.TestCase):
    def test_compile_ctp_test_rig_non_mutating_and_separated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            summary = compile_ctp_test_rig(repo_root=REPO_ROOT, output_dir=out_dir)
            self.assertEqual(summary["schema"], CTP_TEST_RIG_SCHEMA)
            self.assertEqual(summary["hardware_status"], "unmeasured")
            self.assertEqual(summary["bench_measurements"], [])
            self.assertIs(summary["simulation_rehearsal_only"], True)
            self.assertEqual(summary["rig_cad_summary"]["interference_count"], 0)
            self.assertEqual(summary["rig_cad_summary"]["floor_clip_count"], 0)
            self.assertEqual(summary["rig_cad_summary"]["fixture_count"], len(RIG_PART_NAMES))

            fixtures = {f["part_name"]: f for f in summary["fixtures"]}
            self.assertEqual(tuple(fixtures.keys()), RIG_PART_NAMES)
            for pname, f in fixtures.items():
                self.assertGreaterEqual(f["triangle_count"], 12, f"{pname}: too few triangles")
                self.assertEqual(
                    f.get("connected_components"),
                    1,
                    f"{pname}: expected 1 watertight connected solid, got {f.get('connected_components')}",
                )
                self.assertLessEqual(abs(f["bounds_mm"]["min_z"]), 1.0, f"{pname}: not seated on Z=0")
                self.assertGreater(f["bounds_mm"]["size_x"], 20.0)
                self.assertGreater(f["bounds_mm"]["size_y"], 20.0)
                self.assertGreater(f["bounds_mm"]["size_z"], 10.0)

            # I1 & I2 physical sizing assertions
            self.assertGreaterEqual(summary["rig_cad_summary"].get("funnel_capacity_ml", 0.0), 500.0)
            self.assertEqual(summary["rig_cad_summary"].get("shroud_inner_opening_mm", 0.0), 236.0)
            self.assertGreaterEqual(summary["rig_cad_summary"].get("shroud_inner_opening_mm", 0.0), 224.0)

            # C4: compiled CAD output must match tracked machines/ctp-test-rig-summary.json
            tracked = validate_ctp_test_rig(REPO_ROOT)
            self.assertEqual(summary["rig_cad_summary"], tracked["rig_cad_summary"])
            self.assertEqual(summary["fixtures"], tracked["fixtures"])
            self.assertEqual(summary["deck_fit_verification"], tracked["deck_fit_verification"])

            for mid in ("d01", "d02", "d03", "d04", "d05"):
                fit = summary["deck_fit_verification"][mid]
                self.assertIs(fit["fit_pass"], True, f"CTP rig deck fit failed on {mid}")
                self.assertGreater(fit["width_clearance_mm"], 50.0)
                self.assertGreater(fit["length_clearance_mm"], 200.0)

            glb_path = out_dir / "ctp_test_rig.glb"
            self.assertTrue(glb_path.exists())
            glb_bytes = glb_path.read_bytes()
            json_len, _ = struct.unpack_from("<II", glb_bytes, 12)
            raw_json = glb_bytes[20 : 20 + json_len].decode("utf-8")
            self.assertIsNone(re.search(r"-0\.0(?![0-9])", raw_json))

    def test_cradle_preview_matches_four_pad_locations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mesh = parse_binary_stl(export_scad_rig_part(
                REPO_ROOT / "cad" / "test_rig" / "ctp_test_rig.scad",
                "occupancy_dummy_ballast_cradle", Path(tmp) / "cradle.stl",
            ))
        cx = (mesh.bounds_min_mm[0] + mesh.bounds_max_mm[0]) / 2
        cy = (mesh.bounds_min_mm[1] + mesh.bounds_max_mm[1]) / 2
        floor = {(x - cx, y - cy) for tri in mesh.triangles for x, y, z in tri if z == 0}
        for sx in (-1, 1):
            for sy in (-1, 1):
                points = [(x * sx, y * sy) for x, y in floor if x * sx > 0 and y * sy > 0]
                self.assertEqual(len(points), 24)
                for dx, dy in PAD:
                    distance_sq = min((x - PAD_X_MM - dx) ** 2 + (y - PAD_Y_MM - dy) ** 2 for x, y in points)
                    self.assertLess(distance_sq, 0.001**2, "Pad polygon differs from the CAD floor vertices")

    def test_gauge_blade_tips_match_opening_screen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mesh = parse_binary_stl(export_scad_rig_part(
                REPO_ROOT / "cad" / "test_rig" / "ctp_test_rig.scad",
                "paw_pinch_go_nogo_gauge", Path(tmp) / "gauge.stl",
            ))
        # Beyond the 34 mm handle, only the three rectangular tips face +Y.
        handle_edge = mesh.bounds_min_mm[1] + SHOULDER_Y
        tips = {}
        for tri in mesh.triangles:
            y = tri[0][1]
            if y > handle_edge and all(v[1] == y for v in tri):
                tips.setdefault(y, set()).update((x, z) for x, _, z in tri)
        for y, (thickness, span), center, length in zip(
            sorted(tips, reverse=True), BLADES_MM, CENTERS_X, LENGTHS, strict=True
        ):
            self.assertEqual(y, handle_edge + length)
            left = mesh.bounds_min_mm[0] + center - span / 2
            self.assertEqual(tips[y], {(left + dx, z) for dx in (0, span) for z in (0, thickness)})

    def test_invalid_rig_part_fails_closed(self) -> None:
        scad_path = REPO_ROOT / "cad" / "test_rig" / "ctp_test_rig.scad"
        self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((ValueError, RuntimeError)):
                export_scad_rig_part(scad_path, "nonexistent_fixture", Path(tmp) / "bad.stl")

    def test_tracked_test_rig_summary_and_tamper_rejected(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        templates = validate_tracked_intake_templates(REPO_ROOT)
        summary = validate_ctp_test_rig(REPO_ROOT, profiles=profiles, templates=templates)
        self.assertEqual(summary["schema"], CTP_TEST_RIG_SCHEMA)

        def _shift_fixture_x(d: dict, delta: float) -> None:
            b = d["fixtures"][0]["bounds_mm"]
            b["min_x"] = round(b["min_x"] + delta, 2)
            b["max_x"] = round(b["max_x"] + delta, 2)

        def _swap_fixture_tris(d: dict) -> None:
            d["fixtures"][0]["triangle_count"] += 1
            d["fixtures"][1]["triangle_count"] -= 1

        tamper_cases = [
            ("hardware_status", lambda d: d.__setitem__("hardware_status", "measured"), r"unmeasured"),
            ("bench_measurements", lambda d: d.__setitem__("bench_measurements", [{"test_id": "CTP-01", "pass": True}]), r"bench_measurements"),
            ("interference_count", lambda d: d["rig_cad_summary"].__setitem__("interference_count", 1), r"interference_count"),
            ("fit_pass", lambda d: d["deck_fit_verification"]["d02"].__setitem__("fit_pass", False), r"drifted"),
            ("bool_interference", lambda d: d["rig_cad_summary"].__setitem__("interference_count", False), r"integer"),
            ("nan_bounds", lambda d: d["fixtures"][0]["bounds_mm"].__setitem__("min_z", float("nan")), r"finite"),
            ("width_clearance", lambda d: d["deck_fit_verification"]["d02"].__setitem__("width_clearance_mm", -500.0), r"drifted"),
            ("total_triangles", lambda d: d["rig_cad_summary"].__setitem__("total_triangles", 9999999), r"total_triangles"),
            ("overlap_bounds", lambda d: d["fixtures"][1].__setitem__("bounds_mm", copy.deepcopy(d["fixtures"][0]["bounds_mm"])), r"AABB overlap"),
            ("scad_source", lambda d: d["rig_cad_summary"].__setitem__("scad_source", "cad/nonexistent.scad"), r"scad_source"),
            ("criteria", lambda d: d["ctp_protocol_matrix"][0].__setitem__("d02_criteria", "WRONG CRITERIA"), r"drifted"),
            ("shroud_exact", lambda d: d["rig_cad_summary"].__setitem__("shroud_inner_opening_mm", 230.0), r"shroud_inner_opening_mm"),
            ("funnel_exact", lambda d: d["rig_cad_summary"].__setitem__("funnel_capacity_ml", 505.0), r"funnel_capacity_ml"),
            ("kit_mass_exact", lambda d: d["rig_cad_summary"].__setitem__("portable_kit_mass_kg", 99.0), r"portable_kit_mass_kg"),
            ("model_glb_path", lambda d: d["rig_cad_summary"].__setitem__("model_glb", "godot/assets/models/d02.glb"), r"model_glb"),
            # Shift min_x & max_x equally so size_x stays self-consistent and the real GLB vertex AABB cross-check triggers
            ("fixture_aabb", lambda d: _shift_fixture_x(d, 2.0), r"AABB.*disagrees with summary"),
            # Transfer +1/-1 triangles between fixtures so sum_tris == total_tris and per-fixture GLB triangle check triggers
            ("fixture_glb_tris", _swap_fixture_tris, r"GLB triangles"),
        ]
        for label, mutate, pattern in tamper_cases:
            with self.subTest(tamper=label):
                bad = copy.deepcopy(summary)
                mutate(bad)
                with self.assertRaisesRegex(SchemaValidationError, pattern):
                    validate_test_rig_summary(bad, REPO_ROOT, profiles=profiles, templates=templates)


if __name__ == "__main__":
    unittest.main()
