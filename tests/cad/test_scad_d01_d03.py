"""OpenSCAD compilation, bounds parity, clearance, and fail-closed tests for D01-D03."""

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


def _aabb_overlap_mm(b1: dict[str, list[float]], b2: dict[str, list[float]]) -> float:
    """Return minimum positive penetration depth across X,Y,Z (0.0 if separated)."""
    overlaps = [
        min(b1["max"][i], b2["max"][i]) - max(b1["min"][i], b2["min"][i])
        for i in range(3)
    ]
    if all(ov > 0.5 for ov in overlaps):
        return min(overlaps)
    return 0.0


class TestOpenScadD01ToD03(unittest.TestCase):
    def test_compile_d01_d02_d03_non_mutating_and_separated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            for mid in ("d01", "d02", "d03"):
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
                    self.assertTrue(receipt.png_path.is_relative_to(out_dir))
                    self.assertTrue(receipt.png_path.exists())
                    self.assertAlmostEqual(receipt.machine_bounds_mm["min"][2], 0.0, delta=1.0)

                    # Moving subassemblies must have zero 3D AABB intersection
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

                    # D02 Rev B/C: production HDPE waste drawer is 80 mm tall at Z=36..116 mm (aligned to DXF bay Z=34..118),
                    # clears d02_frame sump pan (Z<=34 mm), and rail crossbars clear d02_belt side rails (|Y|>=282 mm)
                    if mid == "d02":
                        drawer_h = pb["waste_drawer"]["max"][2] - pb["waste_drawer"]["min"][2]
                        self.assertAlmostEqual(
                            drawer_h,
                            80.0,
                            delta=1.0,
                            msg=f"D02 Rev C waste_drawer height expected 80 mm, got {drawer_h:.1f} mm",
                        )
                        self.assertAlmostEqual(
                            pb["waste_drawer"]["min"][2],
                            36.0,
                            delta=1.0,
                            msg=f"D02 Rev C waste_drawer min_z expected 36 mm (DXF bay datum), got {pb['waste_drawer']['min'][2]:.1f}",
                        )
                        from dog_machines.stl_to_glb import parse_binary_stl

                        frame_stl = out_dir / "d02_frame_chk.stl"
                        export_scad_part_stl(
                            REPO_ROOT / "cad" / "machines" / "d02_underdeck_washdown.scad",
                            "frame",
                            frame_stl,
                        )
                        fmesh = parse_binary_stl(frame_stl)
                        # Check no frame geometry AABB overlaps the drawer bay (X in [-495,-185], |Y|<260, Z in [34.5,117.5])
                        # or pierces d02_belt side rails (X in [-510,640], |Y| in [282.5,297.5], Z in [185,251])
                        for (v0, v1, v2) in fmesh.triangles:
                            tx0, tx1 = min(v0[0], v1[0], v2[0]), max(v0[0], v1[0], v2[0])
                            ty0, ty1 = min(v0[1], v1[1], v2[1]), max(v0[1], v1[1], v2[1])
                            tz0, tz1 = min(v0[2], v1[2], v2[2]), max(v0[2], v1[2], v2[2])
                            if tx1 > -495.0 and tx0 < -185.0 and ty1 > -260.0 and ty0 < 260.0 and tz1 > 34.5 and tz0 < 117.5:
                                self.fail(
                                    f"D02 frame sump/structure intrudes into waste_drawer bay: tri Z=[{tz0:.1f},{tz1:.1f}]"
                                )
                            if tx1 > -510.0 and tx0 < 640.0 and tz1 > 185.0 and tz0 < 251.0:
                                if (ty1 > 282.5 and ty0 < 297.5) or (ty1 > -297.5 and ty0 < -282.5):
                                    self.fail(
                                        f"D02 frame rail crossbar pierces d02_belt side rail: tri X=[{tx0:.1f},{tx1:.1f}] Y=[{ty0:.1f},{ty1:.1f}] Z=[{tz0:.1f},{tz1:.1f}]"
                                    )

                    # D03 potty_gate and hinged belt must clear the rear wall cabinet & wash_bar,
                    # and d03_belt must carry the hinged 726 mm fold rails & front legs (X=-86..+640, Z>=0)
                    if mid == "d03":
                        self.assertGreaterEqual(pb["potty_gate"]["min"][0], -360.0)
                        self.assertGreaterEqual(pb["belt"]["min"][0], pb["potty_gate"]["max"][0])
                        self.assertAlmostEqual(pb["belt"]["min"][0], -86.0, delta=2.0)
                        self.assertAlmostEqual(pb["belt"]["max"][0], 640.0, delta=2.0)
                        self.assertAlmostEqual(pb["belt"]["min"][2], 0.0, delta=1.0)

    def test_invalid_part_name_fails_closed(self) -> None:
        scad_path = REPO_ROOT / "cad" / "machines" / "d01_rear_dock_mill.scad"
        self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((ValueError, RuntimeError)):
                export_scad_part_stl(scad_path, "nonexistent_part", Path(tmp) / "bad.stl")


if __name__ == "__main__":
    unittest.main()
