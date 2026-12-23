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
                        self.assertEqual(
                            stats.open_endpoint_count,
                            0,
                            f"{plate['plate_id']}: open contour endpoints={stats.open_endpoint_count}",
                        )
                        self.assertEqual(
                            stats.retracing_segment_count,
                            0,
                            f"{plate['plate_id']}: retracing/duplicate segments={stats.retracing_segment_count}",
                        )
                        self.assertEqual(
                            stats.closed_loop_count,
                            plate["expected_loop_count"],
                            f"{plate['plate_id']}: expected {plate['expected_loop_count']} disjoint closed loops, got {stats.closed_loop_count}",
                        )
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
        # Review Focus #1 (Wave 2): unknown -D plate= must fail closed on both D02 & D05
        for scad_name in ("d02_plates.scad", "d05_plates.scad"):
            scad_path = REPO_ROOT / "cad" / "dxf" / scad_name
            self.assertTrue(scad_path.exists(), f"Missing {scad_path}")
            with tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises((ValueError, RuntimeError)):
                    export_scad_plate_dxf(scad_path, "nonexistent_plate", Path(tmp) / "bad.dxf")

    def test_parse_dxf_geometry_supports_arc_entities(self) -> None:
        # Stadium slot built from 2 LINEs + 2 semicircular ARCs (width=100, height=20)
        dxf_text = "\n".join([
            "0", "SECTION", "2", "ENTITIES",
            "0", "LINE", "10", "0.0", "20", "10.0", "11", "80.0", "21", "10.0",
            "0", "LINE", "10", "80.0", "20", "-10.0", "11", "0.0", "21", "-10.0",
            "0", "ARC", "10", "80.0", "20", "0.0", "40", "10.0", "50", "270.0", "51", "90.0",
            "0", "ARC", "10", "0.0", "20", "0.0", "40", "10.0", "50", "90.0", "51", "270.0",
            "0", "ENDSEC", "0", "EOF", "",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "arc_slot.dxf"
            p.write_text(dxf_text, encoding="utf-8")
            stats = parse_dxf_geometry(p)
            self.assertEqual(stats.entity_count, 4)
            self.assertAlmostEqual(stats.width_mm, 100.0, delta=0.5)
            self.assertAlmostEqual(stats.height_mm, 20.0, delta=0.5)
            self.assertEqual(stats.open_endpoint_count, 0)
            self.assertEqual(stats.closed_loop_count, 1)

            # I8: tiny 0.1-deg arc must not emit false retracing; r<=0 and code 230=-1 must fail closed
            tiny_arc = Path(tmp) / "tiny_arc.dxf"
            tiny_arc.write_text(
                "\n".join([
                    "0", "SECTION", "2", "ENTITIES",
                    "0", "ARC", "10", "0.0", "20", "0.0", "40", "10.0", "50", "0.0", "51", "0.1",
                    "0", "ENDSEC", "0", "EOF", "",
                ]),
                encoding="utf-8",
            )
            tiny_stats = parse_dxf_geometry(tiny_arc)
            self.assertEqual(tiny_stats.retracing_segment_count, 0)

            bad_r = Path(tmp) / "bad_r.dxf"
            bad_r.write_text(
                "\n".join([
                    "0", "SECTION", "2", "ENTITIES",
                    "0", "ARC", "10", "0.0", "20", "0.0", "40", "-5.0", "50", "0.0", "51", "90.0",
                    "0", "ENDSEC", "0", "EOF", "",
                ]),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                parse_dxf_geometry(bad_r)

            bad_ocs = Path(tmp) / "bad_ocs.dxf"
            bad_ocs.write_text(
                "\n".join([
                    "0", "SECTION", "2", "ENTITIES",
                    "0", "ARC", "10", "0.0", "20", "0.0", "40", "10.0", "50", "0.0", "51", "90.0", "230", "-1.0",
                    "0", "ENDSEC", "0", "EOF", "",
                ]),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                parse_dxf_geometry(bad_ocs)

    def test_tracked_dxf_packs_and_manifest_tamper_rejected(self) -> None:
        import copy
        from dog_machines.dxf_packs import validate_dxf_pack_manifest
        from dog_machines.schemas import SchemaValidationError

        manifests = validate_all_dxf_packs(REPO_ROOT)
        self.assertEqual(tuple(sorted(manifests.keys())), DXF_PACK_MACHINES)

        # Tampering with thickness_mm or duplicating a plate must fail validation
        bad_thick = copy.deepcopy(manifests["d02"])
        bad_thick["plates"][0]["thickness_mm"] = 99.0
        with self.assertRaises(SchemaValidationError):
            validate_dxf_pack_manifest(bad_thick, "d02", REPO_ROOT)

        bad_dup = copy.deepcopy(manifests["d02"])
        bad_dup["plates"][1] = copy.deepcopy(bad_dup["plates"][0])
        with self.assertRaises(SchemaValidationError):
            validate_dxf_pack_manifest(bad_dup, "d02", REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
