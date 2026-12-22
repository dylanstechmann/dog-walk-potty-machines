"""OpenSCAD compilation, bounds parity, and doorway checks for D04-D06."""

from __future__ import annotations

import unittest
from pathlib import Path

from dog_machines.home_fit import DOORWAY_MIN_DIM_LIMIT_MM
from dog_machines.scad_pipeline import (
    REQUIRED_PART_NAMES,
    compile_machine_scad,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestOpenScadD04ToD06(unittest.TestCase):
    def test_compile_d04_d05_d06_to_glb_and_png(self) -> None:
        extents_by_id: dict[str, tuple[float, float, float]] = {}
        for mid in ("d04", "d05", "d06"):
            with self.subTest(machine_id=mid):
                receipt = compile_machine_scad(
                    mid,
                    repo_root=REPO_ROOT,
                    render_png=True,
                    check_bounds=True,
                )
                self.assertTrue(receipt.glb_path.exists())
                self.assertGreater(receipt.glb_report.file_size_bytes, 1024)
                self.assertEqual(receipt.glb_report.part_names, REQUIRED_PART_NAMES)
                self.assertIsNotNone(receipt.png_path)
                assert receipt.png_path is not None
                self.assertTrue(receipt.png_path.exists())
                self.assertGreater(receipt.png_path.stat().st_size, 1024)
                self.assertAlmostEqual(receipt.machine_bounds_mm["min"][2], 0.0, delta=2.5)
                extents_by_id[mid] = receipt.machine_extents_mm

        # D04 passes doorway snugly (<= 760 mm width), D05 passes easily,
        # and D06 commercial tunnel honestly exceeds 760 mm doorway width.
        self.assertLessEqual(extents_by_id["d04"][1], DOORWAY_MIN_DIM_LIMIT_MM)
        self.assertLessEqual(extents_by_id["d05"][1], DOORWAY_MIN_DIM_LIMIT_MM)
        self.assertGreater(extents_by_id["d06"][1], DOORWAY_MIN_DIM_LIMIT_MM)


if __name__ == "__main__":
    unittest.main()
