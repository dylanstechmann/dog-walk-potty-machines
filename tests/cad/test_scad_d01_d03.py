"""OpenSCAD compilation, bounds parity, and fail-closed export tests for D01-D03."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dog_machines.scad_pipeline import (
    REQUIRED_PART_NAMES,
    compile_machine_scad,
    export_scad_part_stl,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestOpenScadD01ToD03(unittest.TestCase):
    def test_compile_d01_d02_d03_to_glb_and_png(self) -> None:
        for mid in ("d01", "d02", "d03"):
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

    def test_invalid_part_name_fails_closed(self) -> None:
        # Review Focus #4: unknown part name must produce empty STL error, never silently succeed
        scad_path = REPO_ROOT / "cad" / "machines" / "d01_rear_dock_mill.scad"
        self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((ValueError, RuntimeError)):
                export_scad_part_stl(scad_path, "nonexistent_part", Path(tmp) / "bad.stl")


if __name__ == "__main__":
    unittest.main()
