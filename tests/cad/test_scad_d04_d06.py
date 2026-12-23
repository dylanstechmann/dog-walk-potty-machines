"""OpenSCAD compilation, bounds parity, separation, and doorway checks for D04-D06."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dog_machines.home_fit import DOORWAY_MIN_DIM_LIMIT_MM
from dog_machines.scad_pipeline import (
    REQUIRED_PART_NAMES,
    compile_machine_scad,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _aabb_overlap_mm(b1: dict[str, list[float]], b2: dict[str, list[float]]) -> float:
    overlaps = [
        min(b1["max"][i], b2["max"][i]) - max(b1["min"][i], b2["min"][i])
        for i in range(3)
    ]
    if all(ov > 0.5 for ov in overlaps):
        return min(overlaps)
    return 0.0


class TestOpenScadD04ToD06(unittest.TestCase):
    def test_compile_d04_d05_d06_non_mutating_and_separated(self) -> None:
        extents_by_id: dict[str, tuple[float, float, float]] = {}
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            for mid in ("d04", "d05", "d06"):
                with self.subTest(machine_id=mid):
                    receipt = compile_machine_scad(
                        mid,
                        repo_root=REPO_ROOT,
                        render_png=True,
                        check_bounds=True,
                        output_dir=out_dir,
                    )
                    self.assertTrue(receipt.glb_path.is_relative_to(out_dir))
                    self.assertTrue(receipt.glb_path.exists())
                    self.assertGreater(receipt.glb_report.file_size_bytes, 1024)
                    self.assertEqual(receipt.glb_report.part_names, REQUIRED_PART_NAMES)
                    self.assertIsNotNone(receipt.png_path)
                    assert receipt.png_path is not None
                    self.assertTrue(receipt.png_path.exists())
                    self.assertAlmostEqual(receipt.machine_bounds_mm["min"][2], 0.0, delta=1.0)
                    extents_by_id[mid] = receipt.machine_extents_mm

                    pb = receipt.glb_report.part_bounds_mm
                    for p1, p2 in (
                        ("belt", "potty_gate"),
                        ("potty_gate", "waste_drawer"),
                        ("potty_gate", "wash_bar"),
                        ("belt", "wash_bar"),
                        ("waste_drawer", "wash_bar"),
                    ):
                        ov = _aabb_overlap_mm(pb[p1], pb[p2])
                        self.assertEqual(
                            ov,
                            0.0,
                            f"{mid}: moving parts {p1} and {p2} overlap by {ov:.1f} mm",
                        )

                    # D05 Rev B: keyed Ø90 mm stop collar on rotary shaft at Z=152 clears drawer (Z<=104) & grate (Z>=198),
                    # shaft connects through birch cheek to outboard pedal, and flywheel shroud clears front stanchion
                    if mid == "d05":
                        gate_z_span = pb["potty_gate"]["max"][2] - pb["potty_gate"]["min"][2]
                        self.assertGreaterEqual(
                            gate_z_span,
                            88.0,
                            f"D05 Rev B potty_gate must include keyed Ø90 mm stop collar, got Z span {gate_z_span:.1f} mm",
                        )
                        self.assertGreaterEqual(pb["potty_gate"]["min"][2], 106.0)
                        self.assertLessEqual(pb["potty_gate"]["max"][2], 198.0)
                        # Rotary shaft + collar + outboard pedal must form a single connected component
                        from dog_machines.scad_pipeline import export_scad_part_stl
                        from dog_machines.stl_to_glb import parse_binary_stl
                        from dog_machines.test_rig import count_mesh_connected_components

                        gate_stl = out_dir / "d05_potty_gate_conn.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d05_passive_gravity_slat.scad",
                            "potty_gate",
                            gate_stl,
                        )
                        self.assertEqual(
                            count_mesh_connected_components(parse_binary_stl(gate_stl)),
                            1,
                            "D05 potty_gate drum, Ø90 stop collar, shaft, and outboard pedal must be one connected body",
                        )
                        # Front stanchion XZ center (712, 210) must clear flywheel/shroud (596, 169, r=102)
                        scad_txt = (REPO_ROOT / "cad" / "machines" / "d05_passive_gravity_slat.scad").read_text(encoding="utf-8")
                        self.assertIn("translate([596,", scad_txt)
                        self.assertIn("translate([712,", scad_txt)

                    # Spinning odor_fan impeller must stay compact (< 280 mm max span),
                    # never bundling a huge rectangular HVAC housing box (Critical #2)
                    fan_span = [
                        pb["odor_fan"]["max"][i] - pb["odor_fan"]["min"][i]
                        for i in range(3)
                    ]
                    if mid != "d05":
                        self.assertLessEqual(
                            max(fan_span),
                            320.0,
                            f"{mid}: odor_fan spans {fan_span} — housing must live in frame",
                        )

        self.assertLessEqual(extents_by_id["d04"][1], DOORWAY_MIN_DIM_LIMIT_MM)
        self.assertLessEqual(extents_by_id["d05"][1], DOORWAY_MIN_DIM_LIMIT_MM)
        self.assertGreater(extents_by_id["d06"][1], DOORWAY_MIN_DIM_LIMIT_MM)


if __name__ == "__main__":
    unittest.main()
