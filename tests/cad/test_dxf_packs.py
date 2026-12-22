"""OpenSCAD 2D CNC/laser DXF compilation, contour/bounds & fail-closed tests for D02 & D05."""

from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.dxf_packs import (
    DXF_PACK_MACHINES,
    DXF_PACK_SCHEMA,
    compile_dxf_pack,
    export_scad_plate_dxf,
    parse_dxf_geometry,
    validate_all_dxf_packs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestDxfPacks(unittest.TestCase):
    def test_compile_d02_and_d05_dxf_packs_non_mutating(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            for mid in DXF_PACK_MACHINES:
                with self.subTest(machine_id=mid):
                    manifest = compile_dxf_pack(
                        mid,
                        repo_root=REPO_ROOT,
                        output_dir=out_dir / mid,
                    )
                    self.assertEqual(manifest["schema"], DXF_PACK_SCHEMA)
                    self.assertEqual(manifest["plate_count"], 6)
                    for plate in manifest["plates"]:
                        dxf_file = out_dir / mid / f"{plate['plate_id']}.dxf"
                        self.assertTrue(dxf_file.exists(), f"Missing {dxf_file}")
                        stats = parse_dxf_geometry(dxf_file)
                        self.assertGreaterEqual(stats.entity_count, 8)
                        self.assertAlmostEqual(
                            stats.width_mm,
                            float(plate["nominal_width_mm"]),
                            delta=1.5,
                        )
                        self.assertAlmostEqual(
                            stats.height_mm,
                            float(plate["nominal_height_mm"]),
                            delta=1.5,
                        )
                    sheet_svg = out_dir / mid / f"{mid}_plates_sheet.svg"
                    self.assertTrue(sheet_svg.exists())
                    root = ET.fromstring(sheet_svg.read_text(encoding="utf-8"))
                    self.assertTrue(root.tag.endswith("svg"))

    def test_invalid_plate_name_fails_closed(self) -> None:
        # Review Focus #1 (Wave 2): unknown -D plate= must fail closed via OpenSCAD assert(false)
        scad_path = REPO_ROOT / "cad" / "dxf" / "d02_plates.scad"
        self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises((ValueError, RuntimeError)):
                export_scad_plate_dxf(scad_path, "nonexistent_plate", Path(tmp) / "bad.dxf")

    def test_tracked_dxf_packs_and_dossier_parity(self) -> None:
        manifests = validate_all_dxf_packs(REPO_ROOT)
        self.assertEqual(tuple(sorted(manifests.keys())), DXF_PACK_MACHINES)


if __name__ == "__main__":
    unittest.main()
