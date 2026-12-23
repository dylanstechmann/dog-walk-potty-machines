"""Unit tests for D02 & D05 CNC/laser stock sheet nesting & fail-closed validator."""

from __future__ import annotations

import copy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.schemas import SHEET_NESTING_SCHEMA, SchemaValidationError
from dog_machines.sheet_nesting import (
    NESTING_MACHINES,
    build_sheet_nesting,
    render_nesting_svg,
    validate_all_sheet_nesting,
    validate_sheet_nesting,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _check_svg_no_box_overlap(svg_text: str) -> int:
    root = ET.fromstring(svg_text)
    boxes: list[tuple[float, float, float, float, str]] = []
    for elem in root.iter():
        if elem.tag.endswith("rect") and elem.attrib.get("data-role") == "sheet-frame":
            x = float(elem.attrib["x"])
            y = float(elem.attrib["y"])
            w = float(elem.attrib["width"])
            h = float(elem.attrib["height"])
            boxes.append((x, y, x + w, y + h, elem.attrib.get("data-id", "")))
    for i in range(len(boxes)):
        ax0, ay0, ax1, ay1, aid = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx0, by0, bx1, by1, bid = boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(f"Overlapping SVG sheet frames: {aid} vs {bid}")
    return len(boxes)


class TestSheetNesting(unittest.TestCase):
    def test_tracked_d02_and_d05_sheet_nesting_and_svgs_pass_parity(self) -> None:
        nested = validate_all_sheet_nesting(REPO_ROOT)
        self.assertEqual(tuple(sorted(nested.keys())), NESTING_MACHINES)

        d02 = nested["d02"]
        self.assertEqual(d02["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d02["hardware_status"], "unmeasured")
        self.assertEqual(d02["total_part_instances"], 36)  # 2+1+29+1+1+2
        self.assertGreaterEqual(d02["total_sheet_count"], 6)

        d05 = nested["d05"]
        self.assertEqual(d05["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d05["hardware_status"], "unmeasured")
        self.assertEqual(d05["total_part_instances"], 8)  # 2+1+1+1+1+2
        self.assertEqual(d05["total_sheet_count"], 6)

        for mid, payload in nested.items():
            svg_path = REPO_ROOT / payload["nesting_svg_path"]
            self.assertTrue(svg_path.exists(), f"Missing {svg_path}")
            svg_txt = svg_path.read_text(encoding="utf-8")
            sheet_count = _check_svg_no_box_overlap(svg_txt)
            self.assertEqual(sheet_count, payload["total_sheet_count"])
            self.assertEqual(svg_txt, render_nesting_svg(payload, REPO_ROOT))

    def test_sheet_nesting_validator_fails_closed_on_overlap_kerf_margin_and_tamper(self) -> None:
        base = build_sheet_nesting("d02", REPO_ROOT)

        # Find the POM-C 29-slat sheet for overlap & kerf tests
        slat_sheet_idx = next(
            idx for idx, s in enumerate(base["sheets"]) if s["material"] == "pom_c_acetal"
        )

        # 1. Overlapping part placement
        overlap = copy.deepcopy(base)
        p0 = overlap["sheets"][slat_sheet_idx]["placements"][0]
        p1 = overlap["sheets"][slat_sheet_idx]["placements"][1]
        p1["x_mm"] = p0["x_mm"]
        p1["y_mm"] = p0["y_mm"]
        with self.assertRaises(SchemaValidationError):
            validate_sheet_nesting(overlap, "d02", REPO_ROOT)

        # 2. Kerf clearance violation (touching at 1.0 mm < 6.35 mm router kerf)
        kerf_bad = copy.deepcopy(base)
        p0 = kerf_bad["sheets"][slat_sheet_idx]["placements"][0]
        p1 = kerf_bad["sheets"][slat_sheet_idx]["placements"][1]
        p1["x_mm"] = p0["x_mm"]
        p1["y_mm"] = p0["y_mm"] + p0["placed_height_mm"] + 1.0
        with self.assertRaises(SchemaValidationError):
            validate_sheet_nesting(kerf_bad, "d02", REPO_ROOT)

        # 3. Sheet edge margin spill
        margin_bad = copy.deepcopy(base)
        margin_bad["sheets"][0]["placements"][0]["x_mm"] = 2.0
        with self.assertRaises(SchemaValidationError):
            validate_sheet_nesting(margin_bad, "d02", REPO_ROOT)

        # 4. Missing plate instance (28 slats instead of 29)
        missing_slat = copy.deepcopy(base)
        missing_slat["sheets"][slat_sheet_idx]["placements"].pop()
        missing_slat["total_part_instances"] -= 1
        with self.assertRaises(SchemaValidationError):
            validate_sheet_nesting(missing_slat, "d02", REPO_ROOT)

        # 5. Status boundary, hardware_status, currency, host path, bool-as-int, and Review Important #5 checks
        for mutate in (
            lambda d: d["status_boundary"].__setitem__("manufacturing_release", True),
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d["sheets"][0].__setitem__("stock_label", "Sheet ($85)"),
            lambda d: d["sheets"][0].__setitem__("stock_label", "/home/vscode/sheet.dxf"),
            lambda d: d.__setitem__("total_sheet_count", True),
            lambda d: d["sheets"][0]["placements"].__setitem__(0, "not_a_dict"),
            lambda d: d["sheets"][slat_sheet_idx]["placements"][1].__setitem__(
                "instance_num", d["sheets"][slat_sheet_idx]["placements"][0]["instance_num"]
            ),
            lambda d: d["sheets"][0]["placements"][0].__setitem__("instance_num", 99),
            lambda d: d["sheets"][0]["placements"][0].__setitem__("dxf_path", "fabrication/d02/wrong.dxf"),
            lambda d: d["sheets"][0].__setitem__("kerf_mm", 0.001),
            lambda d: d["sheets"][0].__setitem__("edge_margin_mm", 0.0),
            lambda d: d["sheets"][0].__setitem__("sheet_width_mm", 9999.0),
            lambda d: d["sheets"][0].__setitem__("process", "hand_scissors"),
            lambda d: d.__setitem__("nesting_svg_path", "docs/nesting/wrong.svg"),
            lambda d: d.__setitem__("dxf_pack_source", "machines/d02/wrong.json"),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_sheet_nesting(bad, "d02", REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
