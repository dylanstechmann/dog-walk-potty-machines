"""OpenSCAD 2D CNC/laser DXF compilation, contour/bounds & fail-closed tests for D02 & D05."""

from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.belts import BELTS
from dog_machines.bench_pack import GRATES
from dog_machines.deck_switches import PIECES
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
                    self.assertEqual(manifest["plate_count"], {"d01": 8, "d02": 7, "d03": 8, "d04": 8, "d05": 6}[mid])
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
        # Unknown -D plate= must fail closed on D01, D02, D03 & D05
        for scad_name in ("d01_plates.scad", "d02_plates.scad", "d03_plates.scad", "d05_plates.scad"):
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

    def test_rev_b_d02_and_d05_dxf_bore_parity(self) -> None:
        from collections import defaultdict

        def _loop_boxes(dxf_path: Path) -> list[tuple[float, float, float, float]]:
            stats = parse_dxf_geometry(dxf_path)
            adj: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
            for x0, y0, x1, y1 in stats.segments:
                p0 = (round(x0 * 100), round(y0 * 100))
                p1 = (round(x1 * 100), round(y1 * 100))
                if p0 != p1:
                    adj[p0].append(p1)
                    adj[p1].append(p0)
            visited: set[tuple[int, int]] = set()
            boxes: list[tuple[float, float, float, float]] = []
            for node in adj:
                if node in visited:
                    continue
                stack, comp = [node], []
                while stack:
                    cur = stack.pop()
                    if cur in visited:
                        continue
                    visited.add(cur)
                    comp.append(cur)
                    stack.extend(nb for nb in adj[cur] if nb not in visited)
                xs = [p[0] / 100.0 for p in comp]
                ys = [p[1] / 100.0 for p in comp]
                boxes.append((min(xs), min(ys), max(xs), max(ys)))
            return boxes

        # Each belt runs between its own side plates, whose bearing bores sit exactly where its rollers are. The frame around
        # it has no bores for them, or the belt could not sink onto its switches.
        def _round_holes(boxes: list[tuple[float, float, float, float]], dia_mm: float) -> list[tuple[float, float]]:
            return sorted(
                ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0) for b in boxes
                if all(abs(size - dia_mm) <= 0.6 for size in (b[2] - b[0], b[3] - b[1]))
            )

        for mid, bore_mm, drawn_about, frame, rotary_x in (
            ("d01", 35.0, (205.0, 180.0), "d01_chassis_side_rail_plate", [-460.0]),
            ("d02", 47.0, (65.0, 218.0), "d02_side_chassis_plate", []),
            ("d03", 35.0, (292.0, 150.0), "d03_fold_deck_side_rail", []),
            ("d04", 35.0, (210.0, 180.0), "d04_base_plinth_side_plate", [-430.0]),
        ):
            belt, folder = BELTS[mid], REPO_ROOT / "fabrication" / mid
            with self.subTest(machine=mid):
                bores = _round_holes(_loop_boxes(folder / f"{mid}_belt_side_plate.dxf"), bore_mm)
                self.assertEqual(len(bores), 2)
                for (x, z), roller_x in zip(bores, (belt.rear_x_mm, belt.front_x_mm), strict=True):
                    self.assertAlmostEqual(x + drawn_about[0], roller_x, delta=0.05)
                    self.assertAlmostEqual(z + drawn_about[1], belt.axis_z_mm, delta=0.05)
                self.assertEqual([round(x, 1) for x, _ in _round_holes(_loop_boxes(folder / f"{frame}.dxf"), bore_mm)], rotary_x)

        # The angles that carry the deck switches bolt to the frame right under them, 45 mm below the deck's underside there.
        # D03's potty dock has its angles on the fixed rails, which have no cutting file.
        for mid, frame, (mid_x, mid_z), undersides in (
            ("d01", "d01_chassis_side_rail_plate", (0.0, 122.0), (214.0, 146.0)),
            ("d02", "d02_side_chassis_plate", (0.0, 140.0), (184.0,)),
            ("d03", "d03_fold_deck_side_rail", (277.0, 152.0), (172.0,)),
            ("d04", "d04_base_plinth_side_plate", (0.0, 122.0), (214.0, 146.0)),
        ):
            with self.subTest(machine=mid):
                holes = [(round(x + mid_x, 1), round(z + mid_z, 1)) for x, z in _round_holes(_loop_boxes(REPO_ROOT / "fabrication" / mid / f"{frame}.dxf"), 5.5)]
                pieces = PIECES[mid][-len(undersides):]
                self.assertEqual(holes, sorted((x + side, under - 45.0) for piece, under in zip(pieces, undersides) for x in piece.x_mm for side in (-6.0, 6.0)))

        # The window in each potty tray is the one that the ribs under the grate are worked out for.
        for mid, grate in GRATES.items():
            with self.subTest(machine=mid):
                sizes = sorted(((b[2] - b[0], b[3] - b[1]) for b in _loop_boxes(REPO_ROOT / "fabrication" / mid / f"{mid}_dock_tray.dxf")), key=lambda size: size[0] * size[1])
                self.assertEqual(tuple(round(side, 1) for side in sizes[-2]), grate.window_mm)

        d02_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d02" / "d02_side_chassis_plate.dxf")
        # Rev C: D02 drawer bay cutout (310x84) centered at Y=-64 mm -> Z=34..118 matching 3D drawer Z=36..116
        d02_bay = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d02_boxes
            if 308.0 <= (b[2] - b[0]) <= 312.0 and 82.0 <= (b[3] - b[1]) <= 86.0
        ]
        self.assertEqual(len(d02_bay), 1, f"Expected 1 drawer bay cutout on D02 side plate, got {d02_bay}")
        self.assertAlmostEqual(d02_bay[0][1], -64.0, delta=1.0)

        # D05 birch side cheek bearing sleeve bores must be Ø42 mm & match 3D d05_belt (772 mm spacing, Y=+49 -> Z=169)
        d05_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d05" / "d05_birch_side_cheek.dxf")
        d05_42 = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d05_boxes
            if 40.5 <= (b[2] - b[0]) <= 43.5 and 40.5 <= (b[3] - b[1]) <= 43.5
        ]
        self.assertEqual(len(d05_42), 2, f"Expected 2 Ø42 mm flanged-sleeve bores on D05 cheek, got {d05_42}")
        self.assertAlmostEqual(abs(d05_42[0][0] - d05_42[1][0]), BELTS["d05"].spacing_mm, delta=0.05)
        for bx, by in d05_42:
            self.assertAlmostEqual(by, 49.0, delta=1.0)
        # D05 rotary shaft Ø28 mm bore centered at Y = +32 mm (Z = 152 mm)
        d05_28 = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d05_boxes
            if 26.5 <= (b[2] - b[0]) <= 29.5 and 26.5 <= (b[3] - b[1]) <= 29.5
        ]
        self.assertEqual(len(d05_28), 1)
        self.assertAlmostEqual(d05_28[0][1], 32.0, delta=1.0)

        # Wave 10A: all 5 residential concepts (D01-D05) have tracked 2D DXF packs
        self.assertEqual(DXF_PACK_MACHINES, ("d01", "d02", "d03", "d04", "d05"))

        # Wave 9A: D01 carbon plenum baffle has central Ø180 mm 45 CFM intake port
        d01_side_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d01" / "d01_chassis_side_rail_plate.dxf")
        d01_baffle_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d01" / "d01_carbon_plenum_baffle.dxf")
        d01_180 = [
            b for b in d01_baffle_boxes
            if 178.0 <= (b[2] - b[0]) <= 182.0 and 178.0 <= (b[3] - b[1]) <= 182.0
        ]
        self.assertEqual(len(d01_180), 1, f"Expected central Ø180 mm intake port on D01 baffle, got {d01_baffle_boxes}")

        # Wave 20: D01, D02, and D05 polycarbonate splash-guard DXFs match their remediated 3D safety_guard spans
        d01_splash_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d01" / "d01_rear_splash_guard_panel.dxf")
        splash_outer = max(d01_splash_boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
        self.assertAlmostEqual(splash_outer[2] - splash_outer[0], 342.0, delta=1.0)
        self.assertAlmostEqual(splash_outer[3] - splash_outer[1], 600.0, delta=1.0)
        bottom_slots = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d01_splash_boxes
            if 20.0 <= (b[2] - b[0]) <= 24.0 and 6.5 <= (b[3] - b[1]) <= 9.5
        ]
        self.assertEqual(len(bottom_slots), 4, f"Expected 4 bottom drip-curb slots on D01 splash panel, got {bottom_slots}")
        for sx, sy in bottom_slots:
            self.assertLess(abs(sx), 140.0)
            self.assertAlmostEqual(sy, -276.0, delta=2.0)

        from dog_machines.cradle_fit import part_vertices
        for mid, plate_name, exp_w, exp_h in (
            ("d01", "d01_rear_splash_guard_panel", 342.0, 600.0),
            ("d02", "d02_splash_guard_panel", 1136.0, 600.0),
            ("d05", "d05_splash_guard_panel", 348.0, 590.0),
        ):
            sg_pts = list(part_vertices(REPO_ROOT / "godot" / "assets" / "models" / f"{mid}.glb", "safety_guard"))
            sg_x_span = max(p[0] for p in sg_pts) - min(p[0] for p in sg_pts)
            sg_z_span = max(p[2] for p in sg_pts) - min(p[2] for p in sg_pts)
            dxf_boxes = _loop_boxes(REPO_ROOT / "fabrication" / mid / f"{plate_name}.dxf")
            dxf_outer = max(dxf_boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
            self.assertAlmostEqual(dxf_outer[2] - dxf_outer[0], exp_w, delta=1.0)
            self.assertAlmostEqual(dxf_outer[3] - dxf_outer[1], exp_h, delta=1.0)
            self.assertAlmostEqual(sg_x_span, dxf_outer[2] - dxf_outer[0], delta=1.5, msg=f"{mid}: 3D vs DXF splash X span mismatch")
            self.assertAlmostEqual(sg_z_span, dxf_outer[3] - dxf_outer[1], delta=1.5, msg=f"{mid}: 3D vs DXF splash Z span mismatch")

        # Important #2 fix: D01 side rail drawer cutout (310x84) centered at Y=-48 -> Z=32..116 matching 3D drawer Z=34..114
        d01_bay = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d01_side_boxes
            if 308.0 <= (b[2] - b[0]) <= 312.0 and 82.0 <= (b[3] - b[1]) <= 86.0
        ]
        self.assertEqual(len(d01_bay), 1, f"Expected 310x84 drawer bay cutout on D01 side rail, got {d01_bay}")
        self.assertAlmostEqual(d01_bay[0][1], -48.0, delta=1.0)
        # Wave 9A Minor #3: D01 outer stanchion M6 bolts align to 3D +/-720 mm
        d01_m6_xs = [
            (b[0] + b[2]) / 2.0
            for b in d01_side_boxes
            if 5.8 <= (b[2] - b[0]) <= 7.2 and 5.8 <= (b[3] - b[1]) <= 7.2
        ]
        self.assertGreaterEqual(len([x for x in d01_m6_xs if abs(abs(x) - 720.0) <= 1.0]), 4)

        # Wave 10A (Review Focus #1): D04 base plinth (310x84 drawer bay at Y=-48), Ø224 mm turret baffle port, and
        # 440x760 mm interior splash liner (non-transposed)
        d04_side_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d04" / "d04_base_plinth_side_plate.dxf")
        d04_bay = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d04_side_boxes
            if 308.0 <= (b[2] - b[0]) <= 312.0 and 82.0 <= (b[3] - b[1]) <= 86.0
        ]
        self.assertEqual(len(d04_bay), 1, f"Expected 310x84 drawer bay cutout on D04 base plinth, got {d04_bay}")
        self.assertAlmostEqual(d04_bay[0][1], -48.0, delta=1.0)

        d04_baffle_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d04" / "d04_rooftop_turret_baffle.dxf")
        d04_224 = [
            b for b in d04_baffle_boxes
            if 222.0 <= (b[2] - b[0]) <= 226.0 and 222.0 <= (b[3] - b[1]) <= 226.0
        ]
        self.assertEqual(len(d04_224), 1, f"Expected central Ø224 mm 80 CFM port on D04 turret baffle, got {d04_baffle_boxes}")

        d04_splash_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d04" / "d04_interior_splash_liner.dxf")
        d04_splash_outer = max(d04_splash_boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))
        self.assertAlmostEqual(d04_splash_outer[2] - d04_splash_outer[0], 440.0, delta=1.0)
        self.assertAlmostEqual(d04_splash_outer[3] - d04_splash_outer[1], 760.0, delta=1.0)
        d04_bottom_slots = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d04_splash_boxes
            if 20.0 <= (b[2] - b[0]) <= 24.0 and 6.5 <= (b[3] - b[1]) <= 9.5
        ]
        self.assertEqual(len(d04_bottom_slots), 4, f"Expected 4 bottom curb slots on D04 splash liner, got {d04_bottom_slots}")
        for sx, sy in d04_bottom_slots:
            self.assertLess(abs(sx), 200.0)
            self.assertAlmostEqual(sy, -356.0, delta=2.0)

        d03_cleat_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d03" / "d03_french_cleat_wall_bar.dxf")
        stud_slots = [
            ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
            for b in d03_cleat_boxes
            if 22.0 <= (b[2] - b[0]) <= 26.0 and 8.0 <= (b[3] - b[1]) <= 10.5
        ]
        self.assertEqual(len(stud_slots), 4, f"Expected 4 wall-stud M8 slots (2 per stud) on D03 cleat, got {stud_slots}")
        xs_unique = sorted({round(x, 1) for x, _ in stud_slots})
        self.assertEqual(len(xs_unique), 2)
        self.assertAlmostEqual(xs_unique[1] - xs_unique[0], 406.4, delta=0.8)

        d03_rail_boxes = _loop_boxes(REPO_ROOT / "fabrication" / "d03" / "d03_fold_deck_side_rail.dxf")
        d03_12 = [b for b in d03_rail_boxes if 11.2 <= (b[2] - b[0]) <= 12.8 and 11.2 <= (b[3] - b[1]) <= 12.8]
        self.assertGreaterEqual(len(d03_12), 1, f"Missing Ø12 mm hinge pivot bore on D03 fold rail: {d03_rail_boxes}")


if __name__ == "__main__":
    unittest.main()
