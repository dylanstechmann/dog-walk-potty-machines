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
    vb_w = float(root.attrib["width"])
    vb_h = float(root.attrib["height"])
    boxes: list[tuple[float, float, float, float, str]] = []
    text_boxes: list[tuple[float, float, float, float, str]] = []
    for elem in root.iter():
        if elem.tag.endswith("rect") and elem.attrib.get("data-role") == "sheet-frame":
            x = float(elem.attrib["x"])
            y = float(elem.attrib["y"])
            w = float(elem.attrib["width"])
            h = float(elem.attrib["height"])
            boxes.append((x, y, x + w, y + h, elem.attrib.get("data-id", "")))
        elif elem.tag.endswith("text"):
            tx = float(elem.attrib.get("x", "0"))
            ty = float(elem.attrib.get("y", "0"))
            fs = float(elem.attrib.get("font-size", "10"))
            txt = (elem.text or "").strip()
            est_w = len(txt) * fs * 0.56
            if tx < 0 or tx + est_w > vb_w + 8.0 or ty < 0 or ty > vb_h:
                raise AssertionError(f"Nesting SVG text overflows viewBox: {txt!r} at ({tx}, {ty})")
            text_boxes.append((tx, ty - fs, tx + est_w, ty + 2.0, txt))
    for i in range(len(boxes)):
        ax0, ay0, ax1, ay1, aid = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx0, by0, bx1, by1, bid = boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(f"Overlapping SVG sheet frames: {aid} vs {bid}")
    for i in range(len(text_boxes)):
        ax0, ay0, ax1, ay1, atxt = text_boxes[i]
        for j in range(i + 1, len(text_boxes)):
            bx0, by0, bx1, by1, btxt = text_boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(f"Overlapping SVG text boxes: {atxt!r} vs {btxt!r}")
    return len(boxes)


class TestSheetNesting(unittest.TestCase):
    def test_tracked_d01_d02_d03_and_d05_sheet_nesting_and_svgs_pass_parity(self) -> None:
        self.assertEqual(NESTING_MACHINES, ("d01", "d02", "d03", "d04", "d05"))
        nested = validate_all_sheet_nesting(REPO_ROOT)
        self.assertEqual(tuple(sorted(nested.keys())), NESTING_MACHINES)

        d01 = nested["d01"]
        self.assertEqual(d01["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d01["hardware_status"], "unmeasured")
        self.assertEqual(d01["total_part_instances"], 52)  # 2+2+1+1+1+1+42+2 (full continuous 42-slat track loop)
        self.assertEqual(d01["total_sheet_count"], 6)
        birch_sheet = next(s for s in d01["sheets"] if s["material"] == "baltic_birch_12mm_sealed")
        self.assertEqual(birch_sheet["sheet_width_mm"], 1525.0)
        self.assertEqual(birch_sheet["sheet_height_mm"], 1525.0)
        self.assertEqual(len(birch_sheet["placements"]), 42)
        readme_txt = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("42×` `12 mm` Baltic birch", readme_txt)
        self.assertIn("1525 × 1525 mm", readme_txt)

        d02 = nested["d02"]
        self.assertEqual(d02["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d02["hardware_status"], "unmeasured")
        self.assertEqual(d02["total_part_instances"], 74)  # 2+2+1+65+1+1+2
        self.assertGreaterEqual(d02["total_sheet_count"], 6)

        # Wave 7A Minor #10: rounded shelf cursor preserves exact >= 6.35 mm gap on the slat sheet
        slat_sh = next(s for s in d02["sheets"] if s["material"] == "pom_c_acetal")
        pls = slat_sh["placements"]
        for i in range(len(pls)):
            for j in range(i + 1, len(pls)):
                a, b = pls[i], pls[j]
                gx = max(b["x_mm"] - (a["x_mm"] + a["placed_width_mm"]), a["x_mm"] - (b["x_mm"] + b["placed_width_mm"]))
                gy = max(b["y_mm"] - (a["y_mm"] + a["placed_height_mm"]), a["y_mm"] - (b["y_mm"] + b["placed_height_mm"]))
                self.assertGreaterEqual(round(max(gx, gy), 6), 6.35)

        d03 = nested["d03"]
        self.assertEqual(d03["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d03["hardware_status"], "unmeasured")
        self.assertEqual(d03["total_part_instances"], 13)  # 2+2+2+2+1+1+1+2
        self.assertGreaterEqual(d03["total_sheet_count"], 5)

        d04 = nested["d04"]
        self.assertEqual(d04["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d04["hardware_status"], "unmeasured")
        self.assertEqual(d04["total_part_instances"], 54)  # 2+2+1+2+1+1+43+2 (full continuous 43-slat loop)
        self.assertEqual(d04["total_sheet_count"], 7)
        d04_birch = next(s for s in d04["sheets"] if s["material"] == "baltic_birch_12mm_sealed")
        self.assertEqual(d04_birch["sheet_width_mm"], 1525.0)
        self.assertEqual(d04_birch["sheet_height_mm"], 1525.0)
        self.assertEqual(len(d04_birch["placements"]), 43)

        d05 = nested["d05"]
        self.assertEqual(d05["schema"], SHEET_NESTING_SCHEMA)
        self.assertEqual(d05["hardware_status"], "unmeasured")
        self.assertEqual(d05["total_part_instances"], 8)  # 2+1+1+1+1+2
        self.assertEqual(d05["total_sheet_count"], 6)

        md_txt = (REPO_ROOT / "docs" / "D02_D05_STOCK_NESTING.md").read_text(encoding="utf-8")
        self.assertIn("2 × 1136 + 6.35 = 2278.35", md_txt)
        self.assertEqual(d02["total_sheet_count"], 8)
        self.assertIn("D01", md_txt)
        self.assertIn("D03", md_txt)
        self.assertIn("D04", md_txt)

        for mid, payload in nested.items():
            svg_path = REPO_ROOT / payload["nesting_svg_path"]
            self.assertTrue(svg_path.exists(), f"Missing {svg_path}")
            svg_txt = svg_path.read_text(encoding="utf-8")
            sheet_count = _check_svg_no_box_overlap(svg_txt)
            self.assertEqual(sheet_count, payload["total_sheet_count"])
            self.assertEqual(svg_txt, render_nesting_svg(payload, REPO_ROOT))

    def test_sheet_nesting_validator_fails_closed_on_overlap_kerf_margin_and_tamper(self) -> None:
        base = build_sheet_nesting("d02", REPO_ROOT)

        # Find the POM-C slat sheet for overlap & kerf tests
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

        # 4. Missing plate instance (one slat short)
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


        # 6. D01 fail-closed overlap check on 20-slat birch core sheet
        d01_base = build_sheet_nesting("d01", REPO_ROOT)
        d01_slat_idx = next(
            idx for idx, s in enumerate(d01_base["sheets"]) if s["material"] == "baltic_birch_12mm_sealed"
        )
        d01_ov = copy.deepcopy(d01_base)
        d01_ov["sheets"][d01_slat_idx]["placements"][1]["x_mm"] = d01_ov["sheets"][d01_slat_idx]["placements"][0]["x_mm"]
        d01_ov["sheets"][d01_slat_idx]["placements"][1]["y_mm"] = d01_ov["sheets"][d01_slat_idx]["placements"][0]["y_mm"]
        with self.assertRaises(SchemaValidationError):
            validate_sheet_nesting(d01_ov, "d01", REPO_ROOT)


if __name__ == "__main__":
    unittest.main()
