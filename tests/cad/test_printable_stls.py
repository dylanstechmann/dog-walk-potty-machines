"""Non-mutating OpenSCAD compilation tests for the 8-part desktop-FDM printable STL pack."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dog_machines.printable_stls import (
    FDM_BUILD_VOLUME_MM,
    PRINTABLE_PART_NAMES,
    compile_printable_stls,
    export_printable_stl,
    validate_tracked_printable_pack,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestPrintableStlsCad(unittest.TestCase):
    def test_compile_all_8_printables_non_mutating_and_parity(self) -> None:
        tracked = validate_tracked_printable_pack(REPO_ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            compiled = compile_printable_stls(
                repo_root=REPO_ROOT,
                output_dir=out_dir,
                render_png=True,
            )
            self.assertEqual(compiled["part_count"], 20)
            self.assertEqual(tuple(p["part_name"] for p in compiled["parts"]), PRINTABLE_PART_NAMES)
            self.assertTrue((out_dir / "printable_stls_kit.png").exists())
            self.assertTrue((out_dir / "printable_stls_kit.glb").exists())
            self.assertEqual(
                (out_dir / "printable_stls_kit.glb").stat().st_size,
                tracked["kit_glb_size_bytes"],
            )

            tracked_by_name = {p["part_name"]: p for p in tracked["parts"]}
            bx, by, bz = FDM_BUILD_VOLUME_MM
            for part in compiled["parts"]:
                pname = part["part_name"]
                self.assertEqual(part["connected_components"], 1, f"{pname}: floating body")
                self.assertAlmostEqual(part["bounds_mm"]["min_z"], 0.0, delta=0.6)
                self.assertLessEqual(part["bounds_mm"]["size_x"], bx)
                self.assertLessEqual(part["bounds_mm"]["size_y"], by)
                self.assertLessEqual(part["bounds_mm"]["size_z"], bz)
                self.assertEqual(part["triangle_count"], tracked_by_name[pname]["triangle_count"])

    def test_unknown_printable_part_fails_closed(self) -> None:
        for scad_name in ("d01_printables.scad", "d02_d05_printables.scad", "d03_printables.scad", "d04_printables.scad"):
            scad = REPO_ROOT / "cad" / "printables" / scad_name
            self.assertTrue(scad.exists(), f"Missing {scad}")
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises((ValueError, RuntimeError)):
                    export_printable_stl(scad, "nonexistent_printable", Path(tmp) / "bad.stl")


if __name__ == "__main__":
    unittest.main()
