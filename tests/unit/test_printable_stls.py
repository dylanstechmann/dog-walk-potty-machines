"""Unit tests for the desktop-FDM 3D-printable STL pack manifest & fail-closed validator."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from dog_machines.printable_stls import (
    FDM_BUILD_VOLUME_MM,
    PRINTABLE_PART_NAMES,
    validate_printable_stl_pack,
    validate_tracked_printable_pack,
)
from dog_machines.schemas import PRINTABLE_STL_PACK_SCHEMA, SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPrintableStlPack(unittest.TestCase):
    def test_tracked_printable_stl_pack_valid_and_within_fdm_envelope(self) -> None:
        manifest = validate_tracked_printable_pack(REPO_ROOT)
        self.assertEqual(manifest["schema"], PRINTABLE_STL_PACK_SCHEMA)
        self.assertEqual(manifest["hardware_status"], "unmeasured")
        self.assertEqual(manifest["part_count"], 8)
        self.assertEqual(tuple(p["part_name"] for p in manifest["parts"]), PRINTABLE_PART_NAMES)

        bx, by, bz = FDM_BUILD_VOLUME_MM
        for part in manifest["parts"]:
            self.assertEqual(part["connected_components"], 1)
            self.assertAlmostEqual(part["bounds_mm"]["min_z"], 0.0, delta=0.6)
            self.assertLessEqual(part["bounds_mm"]["size_x"], bx)
            self.assertLessEqual(part["bounds_mm"]["size_y"], by)
            self.assertLessEqual(part["bounds_mm"]["size_z"], bz)
            stl_path = REPO_ROOT / part["stl_path"]
            self.assertTrue(stl_path.exists(), f"Missing tracked STL {stl_path}")
            self.assertGreater(stl_path.stat().st_size, 84)

    def test_printable_stl_validator_fails_closed_on_tamper(self) -> None:
        base = validate_tracked_printable_pack(REPO_ROOT)

        for mutate in (
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d["status_boundary"].__setitem__("manufacturing_release", True),
            lambda d: d["parts"][0].__setitem__("connected_components", 2),
            lambda d: d["parts"][0]["bounds_mm"].__setitem__("size_x", 999.0),
            lambda d: d["parts"][0].__setitem__("triangle_count", True),
            lambda d: d["parts"][0].__setitem__("material", "PETG ($25 spool)"),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_printable_stl_pack(bad, REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
