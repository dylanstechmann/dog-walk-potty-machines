"""Unit tests for D02, D03 & D05 build manuals, wiring harness/linkage schedules & shop checklists."""

from __future__ import annotations

import copy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.build_manual import (
    BUILD_MANUAL_MACHINES,
    _load_shared_context,
    build_machine_manual,
    render_harness_or_linkage_svg,
    validate_all_build_manuals,
    validate_build_manual,
)
from dog_machines.schemas import BUILD_MANUAL_SCHEMA, SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


def _check_svg_no_box_overlap(svg_text: str) -> tuple[int, int]:
    root = ET.fromstring(svg_text)
    vb = [float(v) for v in root.attrib["viewBox"].split()]
    vb_w, vb_h = vb[2], vb[3]
    boxes: list[tuple[float, float, float, float, str, str]] = []
    text_boxes: list[tuple[float, float, float, float, str]] = []
    for elem in root.iter():
        role = elem.attrib.get("data-role")
        if elem.tag.endswith("rect") and role in ("node-box", "wire-tag"):
            x = float(elem.attrib["x"])
            y = float(elem.attrib["y"])
            w = float(elem.attrib["width"])
            h = float(elem.attrib["height"])
            boxes.append((x, y, x + w, y + h, role, elem.attrib.get("data-id", "")))
        elif elem.tag.endswith("text"):
            tx = float(elem.attrib.get("x", "0"))
            ty = float(elem.attrib.get("y", "0"))
            fs = float(elem.attrib.get("font-size", "10"))
            txt = (elem.text or "").strip()
            est_w = max(8.0, len(txt) * fs * 0.58)
            anchor = elem.attrib.get("text-anchor", "start")
            if anchor == "middle":
                x0, x1 = tx - est_w / 2.0, tx + est_w / 2.0
            elif anchor == "end":
                x0, x1 = tx - est_w, tx
            else:
                x0, x1 = tx, tx + est_w
            y0, y1 = ty - fs * 0.82, ty + fs * 0.14
            if x0 < -2.0 or x1 > vb_w + 2.0 or y0 < -2.0 or y1 > vb_h + 2.0:
                raise AssertionError(
                    f"SVG <text> bbox [{x0:.1f},{y0:.1f}]..[{x1:.1f},{y1:.1f}] overflows viewBox {vb_w}x{vb_h}: {txt!r}"
                )
            text_boxes.append((x0, y0, x1, y1, txt))
    for i in range(len(boxes)):
        ax0, ay0, ax1, ay1, arole, aid = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx0, by0, bx1, by1, brole, bid = boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(
                    f"Overlapping SVG boxes ({arole}:{aid} vs {brole}:{bid})"
                )
    for i in range(len(text_boxes)):
        ax0, ay0, ax1, ay1, atxt = text_boxes[i]
        for j in range(i + 1, len(text_boxes)):
            bx0, by0, bx1, by1, btxt = text_boxes[j]
            if ax0 < bx1 and ax1 > bx0 and ay0 < by1 and ay1 > by0:
                raise AssertionError(
                    f"Overlapping SVG <text> bboxes ({atxt!r} vs {btxt!r})"
                )
    nodes = sum(1 for b in boxes if b[4] == "node-box")
    tags = sum(1 for b in boxes if b[4] == "wire-tag")
    return nodes, tags


class TestBuildManual(unittest.TestCase):
    ctx: dict[str, object]

    @classmethod
    def setUpClass(cls) -> None:
        cls.ctx = _load_shared_context(REPO_ROOT)

    def test_tracked_d01_d02_d03_and_d05_build_manuals_svgs_and_checklists_pass_parity(self) -> None:
        self.assertEqual(BUILD_MANUAL_MACHINES, ("d01", "d02", "d03", "d04", "d05"))
        manuals = validate_all_build_manuals(REPO_ROOT)
        self.assertEqual(tuple(sorted(manuals.keys())), BUILD_MANUAL_MACHINES)

        d01 = manuals["d01"]
        self.assertEqual(d01["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d01["cad_revision"], "rev_c")
        self.assertEqual(d01["hardware_status"], "unmeasured")
        self.assertEqual(d01["bench_measurements"], [])
        self.assertEqual(d01["electrical_wire_count"], 22)
        self.assertEqual(len(d01["wiring_harness"]), 22)
        self.assertEqual(len(d01["terminal_blocks"]), 4)
        self.assertEqual(len(d01["mechanical_linkages"]), 4)
        self.assertEqual(len(d01["assembly_stages"]), 7)
        self.assertGreaterEqual(len(d01["pre_power_safety_gates"]), 5)
        d01_tf_in = {w["via_terminal_block"] for w in d01["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d01_tf_out = {w["via_terminal_block"] for w in d01["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertEqual(d01_tf_in, {"TB4:3"})
        self.assertEqual(d01_tf_out, {"TB4:4"})
        d01_paw_in = [w for w in d01["wiring_harness"] if w["to_component"] == "PAW1"]
        d01_paw_out = [w for w in d01["wiring_harness"] if w["from_component"] == "PAW1"]
        self.assertEqual(len(d01_paw_in), 2)
        self.assertEqual({w["to_terminal"] for w in d01_paw_out}, {"S12", "S22"})

        d02 = manuals["d02"]
        self.assertEqual(d02["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d02["hardware_status"], "unmeasured")
        self.assertEqual(d02["bench_measurements"], [])
        self.assertEqual(d02["electrical_wire_count"], 24)
        self.assertEqual(len(d02["wiring_harness"]), 24)
        self.assertEqual(len(d02["terminal_blocks"]), 4)
        self.assertEqual(len(d02["assembly_stages"]), 8)
        self.assertGreaterEqual(len(d02["pre_power_safety_gates"]), 5)

        # Critical #1 & #2 & Important #6: verify non-shared TFUSE1 terminals, dual-channel OCC1->PAW1->KSAFE1 STO,
        # separate 5 V LPS buck feed vs OPTO_TX signal, and 1:1 terminal_blocks parity
        wires_by_id = {w["wire_id"]: w for w in d02["wiring_harness"]}
        tfuse_in_tbs = {w["via_terminal_block"] for w in d02["wiring_harness"] if w["to_component"] == "TFUSE1"}
        tfuse_out_tbs = {w["via_terminal_block"] for w in d02["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertTrue(tfuse_in_tbs and tfuse_out_tbs)
        self.assertEqual(tfuse_in_tbs & tfuse_out_tbs, set(), "TFUSE1 IN and OUT must never share a DIN terminal")
        paw_in = [w for w in d02["wiring_harness"] if w["to_component"] == "PAW1"]
        paw_out = [w for w in d02["wiring_harness"] if w["from_component"] == "PAW1"]
        self.assertEqual(len(paw_in), 2, "PAW1 must be fed on BOTH STO channels (Ch1 & Ch2)")
        self.assertEqual(len(paw_out), 2, "PAW1 must return on BOTH STO channels (S12 & S22)")
        self.assertEqual({w["to_terminal"] for w in paw_out}, {"S12", "S22"})
        for w in d02["wiring_harness"]:
            self.assertNotIn("S11/S12", w["to_terminal"])
            self.assertNotIn("S22/A1", w["to_terminal"])
        mcu_opto_tbs = {w["via_terminal_block"] for w in d02["wiring_harness"] if w["to_component"] == "BELT_M" and w["from_component"] == "MCU1"}
        mcu_pwr_tbs = {w["via_terminal_block"] for w in d02["wiring_harness"] if w["to_component"] == "MCU1"}
        self.assertTrue(mcu_opto_tbs and mcu_pwr_tbs)
        self.assertEqual(mcu_opto_tbs & mcu_pwr_tbs, set(), "MCU1 power rail and OPTO_TX signal must not share a terminal")
        self.assertIn("W-D02-24", wires_by_id)

        d04 = manuals["d04"]
        self.assertEqual(d04["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d04["cad_revision"], "rev_c")
        self.assertEqual(d04["hardware_status"], "unmeasured")
        self.assertEqual(d04["bench_measurements"], [])
        self.assertEqual(d04["electrical_wire_count"], 22)
        self.assertEqual(len(d04["wiring_harness"]), 22)
        self.assertEqual(len(d04["terminal_blocks"]), 4)
        self.assertEqual(len(d04["mechanical_linkages"]), 4)
        self.assertEqual(len(d04["assembly_stages"]), 7)
        self.assertGreaterEqual(len(d04["pre_power_safety_gates"]), 5)
        d04_tf_in = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d04_tf_out = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertEqual(d04_tf_in, {"TB4:3"})
        self.assertEqual(d04_tf_out, {"TB4:4"})
        d04_port_in = [w for w in d04["wiring_harness"] if w["to_component"] == "PORT1"]
        d04_port_out = [w for w in d04["wiring_harness"] if w["from_component"] == "PORT1"]
        self.assertEqual(len(d04_port_in), 2)
        self.assertEqual({w["to_terminal"] for w in d04_port_out}, {"S12", "S22"})

        # Wave 9A Ruling #3 closure: D02 harness SVG TAG-TB23 accurately names KSAFE1->TB3 STO wires
        d02_svg = (REPO_ROOT / "docs" / "manuals" / "d02_harness_diagram.svg").read_text(encoding="utf-8")
        self.assertNotIn("W-D02-05/06 TB2-&gt;TB3", d02_svg)
        self.assertIn("W-D02-09/12 KSAFE1-&gt;TB3", d02_svg)

        d03 = manuals["d03"]
        self.assertEqual(d03["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d03["cad_revision"], "rev_c")
        self.assertEqual(d03["hardware_status"], "unmeasured")
        self.assertEqual(d03["bench_measurements"], [])
        self.assertEqual(d03["electrical_wire_count"], 22)
        self.assertEqual(len(d03["wiring_harness"]), 22)
        self.assertEqual(len(d03["terminal_blocks"]), 4)
        self.assertEqual(len(d03["mechanical_linkages"]), 4)
        self.assertEqual(len(d03["assembly_stages"]), 7)
        self.assertGreaterEqual(len(d03["pre_power_safety_gates"]), 5)
        d03_tf_in = {w["via_terminal_block"] for w in d03["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d03_tf_out = {w["via_terminal_block"] for w in d03["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertTrue(d03_tf_in and d03_tf_out and (d03_tf_in & d03_tf_out) == set())
        stow_in = [w for w in d03["wiring_harness"] if w["to_component"] == "STOW1"]
        stow_out = [w for w in d03["wiring_harness"] if w["from_component"] == "STOW1"]
        self.assertEqual(len(stow_in), 2)
        self.assertEqual({w["to_terminal"] for w in stow_out}, {"S12", "S22"})

        d04 = manuals["d04"]
        self.assertEqual(d04["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d04["hardware_status"], "unmeasured")
        self.assertEqual(d04["bench_measurements"], [])
        self.assertEqual(d04["electrical_wire_count"], 22)
        self.assertEqual(len(d04["wiring_harness"]), 22)
        self.assertEqual(len(d04["terminal_blocks"]), 4)
        self.assertEqual(len(d04["mechanical_linkages"]), 4)
        self.assertEqual(len(d04["assembly_stages"]), 7)
        self.assertGreaterEqual(len(d04["pre_power_safety_gates"]), 5)
        d04_tf_in = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d04_tf_out = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertTrue(d04_tf_in and d04_tf_out and (d04_tf_in & d04_tf_out) == set())
        port_in = [w for w in d04["wiring_harness"] if w["to_component"] == "PORT1"]
        port_out = [w for w in d04["wiring_harness"] if w["from_component"] == "PORT1"]
        self.assertEqual(len(port_in), 2)
        self.assertEqual({w["to_terminal"] for w in port_out}, {"S12", "S22"})

        d05 = manuals["d05"]
        self.assertEqual(d05["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d05["hardware_status"], "unmeasured")
        self.assertEqual(d05["bench_measurements"], [])
        self.assertEqual(d05["electrical_wire_count"], 0)
        self.assertEqual(d05["wiring_harness"], [])
        self.assertEqual(d05["terminal_blocks"], [])
        self.assertEqual(len(d05["mechanical_linkages"]), 8)
        self.assertEqual(len(d05["assembly_stages"]), 7)

        for mid, manual in manuals.items():
            svg_path = REPO_ROOT / manual["diagram_svg_path"]
            md_path = REPO_ROOT / manual["manual_md_path"]
            chk_path = REPO_ROOT / manual["shop_checklist_md_path"]
            for p in (svg_path, md_path, chk_path):
                self.assertTrue(p.exists(), f"Missing generated artifact: {p}")
            svg_txt = svg_path.read_text(encoding="utf-8")
            # Review Important #1: zero double-escaped HTML entities in any harness/linkage SVG
            self.assertNotIn("&amp;amp;", svg_txt, f"{mid}: double-escaped &amp;amp; found in SVG")
            node_count, tag_count = _check_svg_no_box_overlap(svg_txt)
            self.assertGreaterEqual(node_count, 10)
            self.assertGreaterEqual(tag_count, 6)
            self.assertEqual(svg_txt, render_harness_or_linkage_svg(manual))
            if mid in ("d01", "d02", "d03", "d04"):
                self.assertIn("75 C DIN Terminal", svg_txt)
                self.assertIn("105 C UL 1015", svg_txt)
                self.assertIn('data-id="TAG-TB23"', svg_txt)
                # Review Important #2: TAG-TB23 conductor route must originate at KSAFE1 (x=692) -> TB3 (x=496), never TB2 (x=300) -> TB3
                self.assertNotIn('d="M 300 448 L 332 448 L 332 490 L 496 490 L 496 466"', svg_txt)
                self.assertIn('d="M 692 280 L 648 280 L 648 490 L 496 490 L 496 466"', svg_txt)
                if mid == "d02":
                    self.assertIn("W-D02-09/12 KSAFE1-&gt;TB3", svg_txt)
                elif mid == "d03":
                    self.assertIn("W-D03-09/12 KSAFE1-&gt;TB3", svg_txt)
                elif mid == "d04":
                    self.assertIn("W-D04-09/12 KSAFE1-&gt;TB3", svg_txt)
                    self.assertIn("LK-D04-01 Fail-Open &lt;=0.4s", svg_txt)
                    d04_md = md_path.read_text(encoding="utf-8")
                    self.assertIn("Wiring Harness", d04_md)
                    self.assertIn("DIN Rail Terminal Block Map", d04_md)
                    self.assertIn("W-D04-01", d04_md)
                    self.assertIn("W-D04-22", d04_md)
                    self.assertIn("`WASH_V` strictly downstream of `TFUSE1`", d04_md)
                    self.assertNotIn("MIST_V", d04_md)
                    self.assertIn("75.0 kg", d04_md)
                    self.assertNotIn("Zero-Electronics Confirmation", d04_md)
                    self.assertNotIn("CTP-06 is blocked with the kit cradle", d04_md)
                    d04_chk = chk_path.read_text(encoding="utf-8")
                    self.assertIn("heavy gravity base", d04_chk)
                    self.assertNotIn("heavy_gravity_base", d04_chk)
            else:
                self.assertIn("Roller-&gt;Eddy", svg_txt)
                self.assertNotIn('d="M 168 378 L 168 428"', svg_txt)

    def test_d02_validator_fails_closed_on_safety_ampacity_torque_and_boundary_tamper(self) -> None:
        ctx = self.ctx
        base = build_machine_manual("d02", REPO_ROOT, ctx=ctx)

        # 1. Missing coverage of a safety-wiring.json net
        missing_net = copy.deepcopy(base)
        missing_net["wiring_harness"] = [
            w for w in missing_net["wiring_harness"] if w["net_id"] != "NET-D02-OCC"
        ]
        missing_net["electrical_wire_count"] = len(missing_net["wiring_harness"])
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(missing_net, "d02", REPO_ROOT, ctx=ctx)

        # 2. MCU1 wire touching KSAFE1 coil / safety channel
        mcu_to_ksafe = copy.deepcopy(base)
        for w in mcu_to_ksafe["wiring_harness"]:
            if w["from_component"] == "MCU1":
                w["to_component"] = "KSAFE1"
                w["to_terminal"] = "A1"
                break
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(mcu_to_ksafe, "d02", REPO_ROOT, ctx=ctx)

        # 3. WASH_V supply wire bypassing 40 C mechanical TFUSE1
        wash_bypass = copy.deepcopy(base)
        for w in wash_bypass["wiring_harness"]:
            if w["to_component"] == "WASH_V":
                w["from_component"] = "KSAFE1"
                w["from_terminal"] = "34"
                break
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(wash_bypass, "d02", REPO_ROOT, ctx=ctx)

        # 4. Undersized AWG wire ampacity (< 1.25x load or < branch fuse rating)
        undersized_awg = copy.deepcopy(base)
        undersized_awg["wiring_harness"][2]["awg"] = 24
        undersized_awg["wiring_harness"][2]["ampacity_a"] = 2.5
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(undersized_awg, "d02", REPO_ROOT, ctx=ctx)

        # 5. Fastener torque drift against bench-prototype-pack.json
        torque_drift = copy.deepcopy(base)
        torque_drift["assembly_stages"][0]["fastener_joints"][0]["recommended_torque_nm"] = 99.0
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(torque_drift, "d02", REPO_ROOT, ctx=ctx)

        # 6. Flipped status boundary, currency string, host path, and bool-as-int
        for mutate in (
            lambda d: d["status_boundary"].__setitem__("physical_operation_authorized", True),
            lambda d: d.__setitem__("hardware_status", "measured"),
            lambda d: d["assembly_stages"][0].__setitem__("title", "Chassis ($250 kit)"),
            lambda d: d["assembly_stages"][0].__setitem__("title", "Load /home/vscode/d02.json"),
            lambda d: d.__setitem__("electrical_wire_count", True),
            # Critical #1 & Important #5 negative checks:
            # 7a. Shared TFUSE1 IN/OUT terminal (shorting across thermal cutoff)
            lambda d: [w.__setitem__("via_terminal_block", "TB4:5") for w in d["wiring_harness"] if w["from_component"] == "TFUSE1"],
            # 7b. Empty pre_power_safety_gates (would crash render_shop_checklist_markdown)
            lambda d: d.__setitem__("pre_power_safety_gates", []),
            # 7c. Load current exceeds upstream branch fuse rating
            lambda d: d["wiring_harness"][0].__setitem__("circuit_max_current_a", 6.0),
            # 7d. Reverse-direction WASH_V bypass (from WASH_V directly to KSAFE1)
            lambda d: [
                (w.__setitem__("from_component", "WASH_V"), w.__setitem__("to_component", "KSAFE1"))
                for w in d["wiring_harness"]
                if w["from_component"] == "TFUSE1"
            ],
            # 7e. MCU1 wire sharing a terminal block position with KSAFE1/TB3
            lambda d: [
                w.__setitem__("via_terminal_block", "TB3:1")
                for w in d["wiring_harness"]
                if w["from_component"] == "MCU1" and w["to_component"] == "BELT_M"
            ],
            # 7f. Drifted tolerance_checks nominal_mm in assembly_stages
            lambda d: d["assembly_stages"][0]["tolerance_checks"][0].__setitem__("nominal_mm", 99.0),
            # 7g. Unknown mechanical_linkages fastener_ref
            lambda d: d["mechanical_linkages"][0].__setitem__("fastener_ref", "FJ-BAD-99"),
            # 7h. Terminal block connected_wires drift
            lambda d: d["terminal_blocks"][0]["terminals"][0]["connected_wires"].clear(),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_build_manual(bad, "d02", REPO_ROOT, ctx=ctx)

    def test_d01_validator_fails_closed_on_tfuse_share_and_mcu_sto_isolation(self) -> None:
        # Review Focus #2: D01 TFUSE1 non-shared DIN terminals & MCU1 isolation
        ctx = self.ctx
        base = build_machine_manual("d01", REPO_ROOT, ctx=ctx)
        # Important #4 & #6: D01 SVG TAG-TB23 accurately names KSAFE1->TB3 STO wires, and manual matches Ø68 mm / 42 slats
        d01_svg = (REPO_ROOT / "docs" / "manuals" / "d01_harness_diagram.svg").read_text(encoding="utf-8")
        self.assertNotIn("W-D01-05/06 TB2-&gt;TB3", d01_svg)
        self.assertIn("W-D01-09/12 KSAFE1-&gt;TB3", d01_svg)
        d01_text = str(base)
        self.assertNotIn("Ø96 mm", d01_text)
        self.assertIn("Ø68 mm", d01_text)
        self.assertIn("42", str(base["assembly_stages"][1]))
        for mutate in (
            lambda d: [w.__setitem__("via_terminal_block", "TB4:3") for w in d["wiring_harness"] if w["from_component"] == "TFUSE1"],
            lambda d: [w.__setitem__("to_component", "KSAFE1") for w in d["wiring_harness"] if w["from_component"] == "MCU1"],
            lambda d: [w.__setitem__("via_terminal_block", "TB3:1") for w in d["wiring_harness"] if w["from_component"] == "MCU1" and w["to_component"] == "GATE_M"],
            lambda d: [w.__setitem__("from_component", "KSAFE1") for w in d["wiring_harness"] if w["to_component"] == "WASH_V"],
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_build_manual(bad, "d01", REPO_ROOT, ctx=ctx)

    def test_d04_validator_fails_closed_on_tfuse_port1_and_mcu_isolation(self) -> None:
        # Review Focus #3: D04 TFUSE1 non-shared DIN terminals, PORT1 dual-channel STO & MCU1 isolation
        ctx = self.ctx
        base = build_machine_manual("d04", REPO_ROOT, ctx=ctx)
        d04_svg = (REPO_ROOT / "docs" / "manuals" / "d04_harness_diagram.svg").read_text(encoding="utf-8")
        self.assertIn("W-D04-09/12 KSAFE1-&gt;TB3", d04_svg)
        for mutate in (
            lambda d: d["shop_checklist"][-1]["rig_fixtures"].remove("occupancy_dummy_ballast_cradle"),
            lambda d: d["shop_checklist"][-1].__setitem__("fixture_blocker", "bogus blocker"),
            lambda d: [w.__setitem__("via_terminal_block", "TB4:3") for w in d["wiring_harness"] if w["from_component"] == "TFUSE1"],
            lambda d: [w.__setitem__("to_component", "KSAFE1") for w in d["wiring_harness"] if w["from_component"] == "MCU1"],
            lambda d: [w.__setitem__("via_terminal_block", "TB3:1") for w in d["wiring_harness"] if w["from_component"] == "MCU1" and w["to_component"] == "GATE_M"],
            lambda d: [w.__setitem__("from_component", "KSAFE1") for w in d["wiring_harness"] if w["to_component"] == "WASH_V"],
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_build_manual(bad, "d04", REPO_ROOT, ctx=ctx)

    def test_d05_validator_fails_closed_on_nonzero_wires_missing_linkage_and_torque_drift(self) -> None:
        ctx = self.ctx
        base = build_machine_manual("d05", REPO_ROOT, ctx=ctx)

        # 1. Any electrical wire injected into 0 W D05 must fail closed
        injected_wire = copy.deepcopy(base)
        injected_wire["electrical_wire_count"] = 1
        injected_wire["wiring_harness"] = [
            {
                "wire_id": "W-D05-BAD",
                "net_id": "NET-D05-K1",
                "from_component": "PAW_DRV",
                "from_terminal": "+24V",
                "via_terminal_block": "TB1",
                "to_component": "EDDY1",
                "to_terminal": "+24V",
                "awg": 18,
                "ampacity_a": 12.0,
                "circuit_max_current_a": 1.0,
                "fuse_id": "F1",
                "fuse_rating_a": 2.0,
                "insulation_color": "Red",
                "termination": "Ferrule",
                "routing_note": "Forbidden on 0 W unit",
            }
        ]
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(injected_wire, "d05", REPO_ROOT, ctx=ctx)

        # 2. Missing mechanical net coverage
        missing_link = copy.deepcopy(base)
        missing_link["mechanical_linkages"] = [
            lk for lk in missing_link["mechanical_linkages"] if lk["net_id"] != "NET-D05-M3"
        ]
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(missing_link, "d05", REPO_ROOT, ctx=ctx)

        # 3. Torque drift on FJ-D05-01
        torque_drift = copy.deepcopy(base)
        torque_drift["assembly_stages"][0]["fastener_joints"][0]["recommended_torque_nm"] = 1.1
        with self.assertRaises(SchemaValidationError):
            validate_build_manual(torque_drift, "d05", REPO_ROOT, ctx=ctx)

    def test_d03_validator_fails_closed_on_stow1_tfuse1_and_mcu_tamper(self) -> None:
        ctx = self.ctx
        base = build_machine_manual("d03", REPO_ROOT, ctx=ctx)

        for mutate in (
            lambda d: [w.__setitem__("to_component", "KSAFE1") for w in d["wiring_harness"] if w["from_component"] == "MCU1"],
            lambda d: [w.__setitem__("from_component", "KSAFE1") for w in d["wiring_harness"] if w["to_component"] == "MIST_V"],
            lambda d: [w.__setitem__("via_terminal_block", "TB4:3") for w in d["wiring_harness"] if w["from_component"] == "TFUSE1"],
            lambda d: d["assembly_stages"][0]["fastener_joints"][0].__setitem__("recommended_torque_nm", 99.0),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                validate_build_manual(bad, "d03", REPO_ROOT, ctx=ctx)


if __name__ == "__main__":
    unittest.main()
