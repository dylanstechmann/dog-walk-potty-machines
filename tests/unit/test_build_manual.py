"""Unit tests for D02, D03 & D05 build manuals, wiring harness/linkage schedules & shop checklists."""

from __future__ import annotations

import copy
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dog_machines.build_manual import (
    BUILD_MANUAL_MACHINES,
    ESTOP_SWITCH,
    RESIDENTIAL_MANUAL_MACHINES,
    _load_shared_context,
    build_machine_manual,
    render_harness_or_linkage_svg,
    validate_all_build_manuals,
    validate_build_manual,
)
from dog_machines.home_fit import MACHINE_POWER_PROFILES_W
from dog_machines.schemas import BUILD_MANUAL_SCHEMA, SchemaValidationError
from dog_machines.sub_bom import part_label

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
    for x0, y0, x1, y1, txt in text_boxes:
        for bx0, by0, bx1, by1, _role, bid in boxes:
            inside = bx0 < (x0 + x1) / 2 < bx1 and by0 < (y0 + y1) / 2 < by1
            if inside and not (bx0 <= x0 and x1 <= bx1 and by0 <= y0 and y1 <= by1):
                raise AssertionError(f"{txt!r} runs out of the {bid} box")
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


def _wire_numbers(line: str) -> set[int]:
    """Expand 'W-D02-43..46', 'Coil W-D02-25/26 | NC 27/28, 48/49', or D06 shorthand '24V 03->32/45' into wire numbers."""
    numbers: set[int] = set()
    for run in re.findall(r"(?:W-D0\d-|NC |, |->|24V |KSAFE1 )(\d\d(?:(?:/|\.\.)\d\d)*)", line):
        if ".." in run:
            first, last = run.split("..")
            numbers.update(range(int(first), int(last) + 1))
        else:
            numbers.update(int(n) for n in run.split("/"))
    return numbers


def _check_harness_drawing(svg_text: str, manual: dict[str, Any]) -> tuple[int, int]:
    """Check each drawn line against its boxes and each printed wire ID against the wire list."""
    wires = manual["wiring_harness"]
    by_number = {int(w["wire_id"][-2:]): w for w in wires}

    def touched(wire: dict[str, Any]) -> set[str]:
        return {wire["from_component"], wire["to_component"], wire["via_terminal_block"].split(":")[0]}

    boxes: dict[str, tuple[float, float, float, float]] = {}
    routes: list[tuple[str, str, list[tuple[float, float]]]] = []
    drawn: set[tuple[str, str]] = set()
    lines: list[tuple[float, float, str]] = []
    for elem in ET.fromstring(svg_text).iter():
        role = elem.attrib.get("data-role")
        if role in ("node-box", "wire-tag"):
            x, y, w, h = (float(elem.attrib[k]) for k in ("x", "y", "width", "height"))
            boxes[elem.attrib["data-id"]] = (x, y, x + w, y + h)
        elif role in ("wire-route", "mechanical-link"):
            numbers = [float(n) for n in re.findall(r"[\d.]+", elem.attrib["d"])]
            start, end = elem.attrib["data-from"], elem.attrib["data-to"]
            if role == "wire-route":
                # A loop goes out to TB3 and back, so its one line stands for both directions.
                drawn.update({(start, end), (end, start)} if "TB3" in (start, end) else {(start, end)})
            routes.append((start, end, list(zip(numbers[::2], numbers[1::2]))))
        elif elem.tag.endswith("text"):
            lines.append((float(elem.attrib["x"]), float(elem.attrib["y"]), elem.text or ""))

    def on_edge(point: tuple[float, float], box: tuple[float, float, float, float]) -> bool:
        (px, py), (x0, y0, x1, y1) = point, box
        return (px in (x0, x1) and y0 <= py <= y1) or (py in (y0, y1) and x0 <= px <= x1)

    wired = set().union(*map(touched, wires))
    parts = {name: box for name, box in boxes.items() if not name.startswith("TAG-")}
    for start, end, points in routes:
        name = f"{start}->{end}"
        if not (on_edge(points[0], parts[start]) and on_edge(points[-1], parts[end])):
            raise AssertionError(f"{name} does not start and end on its boxes: {points}")
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            if ax != bx and ay != by:
                raise AssertionError(f"{name} has a diagonal segment")
            for other, (x0, y0, x1, y1) in parts.items():
                if max(ax, bx) > x0 and min(ax, bx) < x1 and max(ay, by) > y0 and min(ay, by) < y1:
                    raise AssertionError(f"{name} crosses the {other} box")
        if {start, end} <= wired and not any({start, end} <= touched(w) for w in wires):
            raise AssertionError(f"{name} is drawn, but no wire joins them")
    # Coil and logic supplies and 0 V returns stay inside TB2 and TB4, so the drawing leaves them out. Nothing else may be.
    # Lines count only in the wire's own direction. Otherwise the brake's feed would hide a missing brake return.
    for w in wires:
        start, end, strip = w["from_component"], w["to_component"], w["via_terminal_block"].split(":")[0]
        left_out = "PSU1" in (start, end) or "0V" in w["to_terminal"]
        through_strip = (start == strip or (start, strip) in drawn) and (end == strip or (strip, end) in drawn)
        if not left_out and (start, end) not in drawn and not through_strip:
            raise AssertionError(f"{w['wire_id']} is not drawn")

    driven = {w["to_component"] for w in wires if w["from_component"] == "MCU1"} - {"PSU1"}
    if {end for start, end, _ in routes if start == "MCU1"} != driven:
        raise AssertionError(f"MCU1 must be drawn to {sorted(driven)} alone")
    on_tb3 = set().union(*(touched(w) for w in wires if w["via_terminal_block"].startswith("TB3:"))) - {"TB3"}
    if {start for start, end, _ in routes if end == "TB3"} != on_tb3:
        raise AssertionError(f"TB3 must be drawn to {sorted(on_tb3)}")

    checked = 0
    for name, (x0, y0, x1, y1) in boxes.items():
        for tx, ty, line in lines:
            if "W-D0" not in line or not (x0 <= tx <= x1 and y0 <= ty <= y1):
                continue
            size = re.search(r"(\d\d) ?AWG", line)
            for number in sorted(_wire_numbers(line)):
                wire = by_number[number]
                checked += 1
                if name in parts and name not in touched(wire):
                    raise AssertionError(f"{name} box lists {wire['wire_id']}, which does not reach it")
                if size and wire["awg"] != int(size[1]):
                    raise AssertionError(f"{name} prints {size[1]} AWG for {wire['wire_id']} ({wire['awg']} AWG)")

    tb2_match = next(
        (
            m
            for _, _, line in lines
            if (m := re.search(r"^(?:24V )?([\d, -]+) (?:Supply \| |\| MCU )([\d, -]+)(?: Logic)?$", line))
        ),
        None,
    )
    if tb2_match is None:
        raise AssertionError("TB2 box is missing its Supply/Logic terminal range line")
    def _expand(group: str) -> set[int]:
        return {n for run in group.split(", ") for n in range(int(run.split("-")[0]), int(run.split("-")[-1]) + 1)}

    printed_supply, printed_logic = (_expand(g) for g in tb2_match.groups())
    tb2_48v_match = next(
        (m for _, _, line in lines if (m := re.search(r"^48V TB2:([\d, -]+) \(Barrier\)", line))),
        None,
    )
    printed_48v = _expand(tb2_48v_match[1]) if tb2_48v_match is not None else set()
    from dog_machines.build_manual import D06_48V_ENDS, _ends
    logic = {int(w["via_terminal_block"][4:]) for w in wires if w["via_terminal_block"].startswith("TB2:") and "MCU1" in touched(w)}
    rail_48v = (
        {int(w["via_terminal_block"][4:]) for w in wires if w["via_terminal_block"].startswith("TB2:") and all(e in D06_48V_ENDS for e in _ends(w))}
        if manual["machine_id"] == "d06"
        else set()
    )
    supply = {int(w["via_terminal_block"][4:]) for w in wires if w["via_terminal_block"].startswith("TB2:")} - logic - rail_48v
    if (printed_supply, printed_logic, printed_48v) != (supply, logic, rail_48v):
        raise AssertionError(
            f"TB2 prints ({sorted(printed_supply)}, {sorted(printed_logic)}, {sorted(printed_48v)}), "
            f"but the wire list has ({sorted(supply)}, {sorted(logic)}, {sorted(rail_48v)})"
        )
    return len(routes), checked


class TestBuildManual(unittest.TestCase):
    ctx: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.ctx = _load_shared_context(REPO_ROOT)

    def assert_wires_rejected(
        self, base: dict[str, Any], message: str, changes: dict[str, dict[str, str]]
    ) -> None:
        """Rewire or add the numbered wires, then expect the validator to name that problem."""
        bad = copy.deepcopy(base)
        wires = {w["wire_id"]: w for w in bad["wiring_harness"]}
        for wire_id, change in changes.items():
            wire = wires.setdefault(wire_id, {**bad["wiring_harness"][-1], "wire_id": wire_id})
            wire["via_terminal_block"] = change.get("via", wire["via_terminal_block"])
            for end in change.keys() & {"from", "to"}:
                part, _, terminal = change[end].partition(":")
                wire.update({f"{end}_component": part, f"{end}_terminal": terminal})
        # Keep the wire count and terminal list in step, so only the wiring itself is wrong.
        bad["wiring_harness"] = list(wires.values())
        bad["electrical_wire_count"] = len(wires)
        on_terminal: dict[str, list[str]] = {}
        for wire in wires.values():
            on_terminal.setdefault(wire["via_terminal_block"], []).append(wire["wire_id"])
        for block in bad["terminal_blocks"]:
            for entry in block["terminals"]:
                entry["connected_wires"] = on_terminal.pop(entry["terminal"], [])
        bad["terminal_blocks"][-1]["terminals"] += [
            {"terminal": name, "connected_wires": wire_ids} for name, wire_ids in on_terminal.items()
        ]
        with self.assertRaisesRegex(SchemaValidationError, re.escape(message)):
            validate_build_manual(bad, bad["machine_id"], REPO_ROOT, ctx=self.ctx)

    def test_tracked_d01_d02_d03_and_d05_build_manuals_svgs_and_checklists_pass_parity(self) -> None:
        self.assertEqual(BUILD_MANUAL_MACHINES, ("d01", "d02", "d03", "d04", "d05", "d06"))
        manuals = validate_all_build_manuals(REPO_ROOT)
        self.assertEqual(tuple(sorted(manuals.keys())), BUILD_MANUAL_MACHINES)

        d01 = manuals["d01"]
        self.assertEqual(d01["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d01["cad_revision"], "rev_c")
        self.assertEqual(d01["hardware_status"], "unmeasured")
        self.assertEqual(d01["bench_measurements"], [])
        self.assertEqual(d01["electrical_wire_count"], 56)
        self.assertEqual(len(d01["wiring_harness"]), 56)
        self.assertEqual(len(d01["terminal_blocks"]), 4)
        self.assertEqual(len(d01["mechanical_linkages"]), 4)
        self.assertEqual(len(d01["assembly_stages"]), 7)
        self.assertEqual(len(d01["pre_power_safety_gates"]), 6)
        d01_tf_in = {w["via_terminal_block"] for w in d01["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d01_tf_out = {w["via_terminal_block"] for w in d01["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertEqual(d01_tf_in, {"TB4:3"})
        self.assertEqual(d01_tf_out, {"TB4:4"})
        d01_paw_in = [w for w in d01["wiring_harness"] if w["to_component"] == "PAW1"]
        d01_paw_out = [w for w in d01["wiring_harness"] if w["from_component"] == "PAW1"]
        self.assertEqual(len(d01_paw_in), 2)
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in d01_paw_out}, {("KEST1", "S12"), ("KEST1", "S22")})

        d02 = manuals["d02"]
        self.assertEqual(d02["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d02["hardware_status"], "unmeasured")
        self.assertEqual(d02["bench_measurements"], [])
        self.assertEqual(d02["electrical_wire_count"], 84)
        self.assertEqual(len(d02["wiring_harness"]), 84)
        self.assertEqual(len(d02["terminal_blocks"]), 4)
        self.assertEqual(len(d02["assembly_stages"]), 8)
        self.assertEqual(len(d02["pre_power_safety_gates"]), 6)

        # Critical #1 & #2 & Important #6: verify non-shared TFUSE1 terminals, dual-channel PAW1->KEST1 E-stop,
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
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in paw_out}, {("KEST1", "S12"), ("KEST1", "S22")})
        for w in d02["wiring_harness"]:
            self.assertNotIn("S11/S12", w["to_terminal"])
            self.assertNotIn("S22/A1", w["to_terminal"])
        mcu_opto_tbs = {w["via_terminal_block"] for w in d02["wiring_harness"] if w["to_component"] == "BELT_M" and w["from_component"] == "MCU1"}
        mcu_pwr_tbs = {w["via_terminal_block"] for w in d02["wiring_harness"] if w["to_component"] == "MCU1"}
        self.assertTrue(mcu_opto_tbs and mcu_pwr_tbs)
        self.assertEqual(mcu_opto_tbs & mcu_pwr_tbs, set(), "MCU1 power rail and OPTO_TX signal must not share a terminal")
        self.assertIn("W-D02-84", wires_by_id)

        d04 = manuals["d04"]
        self.assertEqual(d04["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d04["cad_revision"], "rev_c")
        self.assertEqual(d04["hardware_status"], "unmeasured")
        self.assertEqual(d04["bench_measurements"], [])
        self.assertEqual(d04["electrical_wire_count"], 54)
        self.assertEqual(len(d04["wiring_harness"]), 54)
        self.assertEqual(len(d04["terminal_blocks"]), 4)
        self.assertEqual(len(d04["mechanical_linkages"]), 4)
        self.assertEqual(len(d04["assembly_stages"]), 7)
        self.assertEqual(len(d04["pre_power_safety_gates"]), 6)
        d04_tf_in = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d04_tf_out = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertEqual(d04_tf_in, {"TB4:3"})
        self.assertEqual(d04_tf_out, {"TB4:4"})
        d04_port_in = [w for w in d04["wiring_harness"] if w["to_component"] == "PORT1"]
        d04_port_out = [w for w in d04["wiring_harness"] if w["from_component"] == "PORT1"]
        self.assertEqual(len(d04_port_in), 2)
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in d04_port_out}, {("KEST1", "S12"), ("KEST1", "S22")})

        # Wave 9A Ruling #3 closure: D02 harness SVG TAG-TB23 accurately names KSAFE1->TB3 STO wires
        d02_svg = (REPO_ROOT / "docs" / "manuals" / "d02_harness_diagram.svg").read_text(encoding="utf-8")
        self.assertNotIn("W-D02-05/06 TB2-&gt;TB3", d02_svg)
        self.assertIn("W-D02-09/12 KSAFE1-&gt;TB3", d02_svg)

        d03 = manuals["d03"]
        self.assertEqual(d03["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d03["cad_revision"], "rev_c")
        self.assertEqual(d03["hardware_status"], "unmeasured")
        self.assertEqual(d03["bench_measurements"], [])
        self.assertEqual(d03["electrical_wire_count"], 60)
        self.assertEqual(len(d03["wiring_harness"]), 60)
        self.assertEqual(len(d03["terminal_blocks"]), 4)
        self.assertEqual(len(d03["mechanical_linkages"]), 5)
        self.assertEqual(len(d03["assembly_stages"]), 7)
        self.assertEqual(len(d03["pre_power_safety_gates"]), 7)
        d03_tf_in = {w["via_terminal_block"] for w in d03["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d03_tf_out = {w["via_terminal_block"] for w in d03["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertTrue(d03_tf_in and d03_tf_out and (d03_tf_in & d03_tf_out) == set())
        stow_in = [w for w in d03["wiring_harness"] if w["to_component"] == "STOW1"]
        stow_out = [w for w in d03["wiring_harness"] if w["from_component"] == "STOW1"]
        self.assertEqual(len(stow_in), 4)
        self.assertEqual(
            {(w["to_component"], w["to_terminal"]) for w in stow_out},
            {("KSAFE1", "S12"), ("KSAFE1", "S22"), ("MCU1", "STOW_IN"), ("MCU1", "STOW_UP_IN")},
        )
        d03_paw_in = [w for w in d03["wiring_harness"] if w["to_component"] == "PAW1"]
        d03_paw_out = [w for w in d03["wiring_harness"] if w["from_component"] == "PAW1"]
        self.assertEqual(len(d03_paw_in), 2)
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in d03_paw_out}, {("KEST1", "S12"), ("KEST1", "S22")})

        d04 = manuals["d04"]
        self.assertEqual(d04["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d04["hardware_status"], "unmeasured")
        self.assertEqual(d04["bench_measurements"], [])
        self.assertEqual(d04["electrical_wire_count"], 54)
        self.assertEqual(len(d04["wiring_harness"]), 54)
        self.assertEqual(len(d04["terminal_blocks"]), 4)
        self.assertEqual(len(d04["mechanical_linkages"]), 4)
        self.assertEqual(len(d04["assembly_stages"]), 7)
        self.assertEqual(len(d04["pre_power_safety_gates"]), 6)
        d04_tf_in = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d04_tf_out = {w["via_terminal_block"] for w in d04["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertTrue(d04_tf_in and d04_tf_out and (d04_tf_in & d04_tf_out) == set())
        port_in = [w for w in d04["wiring_harness"] if w["to_component"] == "PORT1"]
        port_out = [w for w in d04["wiring_harness"] if w["from_component"] == "PORT1"]
        self.assertEqual(len(port_in), 2)
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in port_out}, {("KEST1", "S12"), ("KEST1", "S22")})

        d05 = manuals["d05"]
        self.assertEqual(d05["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d05["hardware_status"], "unmeasured")
        self.assertEqual(d05["bench_measurements"], [])
        self.assertEqual(d05["electrical_wire_count"], 0)
        self.assertEqual(d05["wiring_harness"], [])
        self.assertEqual(d05["terminal_blocks"], [])
        self.assertEqual(len(d05["mechanical_linkages"]), 8)
        self.assertEqual(len(d05["assembly_stages"]), 7)

        d06 = manuals["d06"]
        self.assertEqual(d06["schema"], BUILD_MANUAL_SCHEMA)
        self.assertEqual(d06["cad_revision"], "concept_v1")
        self.assertEqual(d06["hardware_status"], "unmeasured")
        self.assertEqual(d06["bench_measurements"], [])
        self.assertEqual(d06["electrical_wire_count"], 89)
        self.assertEqual(len(d06["wiring_harness"]), 89)
        self.assertEqual(len(d06["terminal_blocks"]), 4)
        self.assertEqual(len(d06["mechanical_linkages"]), 2)
        self.assertEqual(len(d06["assembly_stages"]), 6)
        self.assertEqual(len(d06["pre_power_safety_gates"]), 6)
        ppg02 = next(g for g in d06["pre_power_safety_gates"] if g["gate_id"] == "PPG-D06-02")
        self.assertIn("KEST1:43", ppg02["check_procedure"])
        self.assertNotIn("KEST1:13", ppg02["check_procedure"])
        d06_tf_in = {w["via_terminal_block"] for w in d06["wiring_harness"] if w["to_component"] == "TFUSE1"}
        d06_tf_out = {w["via_terminal_block"] for w in d06["wiring_harness"] if w["from_component"] == "TFUSE1"}
        self.assertEqual(d06_tf_in, {"TB4:5"})
        self.assertEqual(d06_tf_out, {"TB4:6"})
        d06_pull_in = [w for w in d06["wiring_harness"] if w["to_component"] == "PULL1"]
        d06_pull_out = [w for w in d06["wiring_harness"] if w["from_component"] == "PULL1"]
        self.assertEqual(len(d06_pull_in), 2)
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in d06_pull_out}, {("KEST1", "S12"), ("KEST1", "S22")})
        d06_rst_out = [w for w in d06["wiring_harness"] if w["from_component"] == "RST1"]
        self.assertEqual({(w["to_component"], w["to_terminal"]) for w in d06_rst_out}, {("KEST1", "S34"), ("KSAFE1", "S34")})
        # Symmetric 10-key source_artifacts across D01-D06 (None for omitted residential packs on D06)
        self.assertEqual(set(d06["source_artifacts"].keys()), set(d01["source_artifacts"].keys()))
        for res_k in ("dxf_pack", "bench_pack", "printable_stl_pack", "ctp_template"):
            self.assertIsNone(d06["source_artifacts"][res_k])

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
            if mid in ("d01", "d02", "d03", "d04", "d06"):
                self.assertIn("75 C DIN Terminal", svg_txt)
                self.assertIn("105 C UL 1015", svg_txt)
                self.assertIn('data-id="TAG-TB23"', svg_txt)
                # Review Important #2: every line joins the boxes it names, so none can run from TB2 to TB3.
                route_count, checked_ids = _check_harness_drawing(svg_txt, manual)
                self.assertGreaterEqual(route_count, 16)
                self.assertGreaterEqual(checked_ids, 30)
                gate_count = len(manual["pre_power_safety_gates"])
                self.assertIn(f"PPG-{manual['code']}-01..{gate_count:02d}", manual["assembly_stages"][-1]["title"])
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
                    self.assertIn("W-D04-36", d04_md)
                    self.assertIn("`WASH_V` strictly downstream of `TFUSE1`", d04_md)
                    self.assertNotIn("MIST_V", d04_md)
                    self.assertIn("75.0 kg", d04_md)
                    self.assertNotIn("Zero-Electronics Confirmation", d04_md)
                    self.assertNotIn("CTP-06 is blocked with the kit cradle", d04_md)
                    d04_chk = chk_path.read_text(encoding="utf-8")
                    self.assertIn("heavy gravity base", d04_chk)
                    self.assertNotIn("heavy_gravity_base", d04_chk)
                elif mid == "d06":
                    self.assertIn("W-D06-09/12 KSAFE1-&gt;TB3", svg_txt)
                    self.assertIn("LK-D06-02 16 N*m Brake", svg_txt)
                    self.assertIn("LK-D06-01 Fail-Closed", svg_txt)
                    d06_md = md_path.read_text(encoding="utf-8")
                    self.assertIn("W-D06-89", d06_md)
                    self.assertIn("`UVC_H` strictly downstream of `TFUSE1`", d06_md)
                    self.assertNotIn("Class-II", d06_md)
                    self.assertNotIn("household mains", d06_md)
                    d06_chk = chk_path.read_text(encoding="utf-8")
                    self.assertIn("Commercial Tier C tunnel", d06_chk)
                    self.assertIn("is intentionally omitted", d06_chk)
                    self.assertNotIn("bench_intake --grade", d06_chk)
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

    def test_drawing_check_catches_wrong_routes_and_wire_ids(self) -> None:
        manual = build_machine_manual("d02", REPO_ROOT, ctx=self.ctx)
        svg = render_harness_or_linkage_svg(manual)
        _check_harness_drawing(svg, manual)
        speed = re.search(r'data-from="FAN1" data-to="MCU1" d="M ([^"]+)"', svg)[1]
        fan_command = f'<path data-role="wire-route" data-from="MCU1" data-to="FAN1" d="M {" L ".join(reversed(speed.split(" L ")))}"/>'
        for old, new, message in (
            ("M 544 700 L 696 700", "M 544 700 L 690 700", "MCU1->KCMD2 does not start and end on its boxes"),
            ("M 812 214 L 812 374", "M 812 214 L 812 374 L 812 420 L 812 374", "KEST1->KSAFE1 crosses the KSAFE1 box"),
            ('data-from="MCU1" data-to="KCMD2" d="M 544 700 L 696 700"',
             'data-from="MCU1" data-to="TB3" d="M 544 650 L 568 650"', "MCU1->TB3 is drawn, but no wire joins them"),
            ("Ch1 W-D02-35/36 | Ch2 W-D02-37/38", "Ch1 W-D02-34/36 | Ch2 W-D02-37/38", "PAW1 box lists W-D02-34"),
            ("W-D02-39/40 | 20 AWG", "W-D02-39/40 | 18 AWG", "RST1 prints 18 AWG for W-D02-39"),
            ("1-6, 14-24 Supply | 7-13, 25-47 Logic", "1-6, 14-23 Supply | 7-13, 25-47 Logic", "TB2 prints"),
            ("1-6, 14-24 Supply | 7-13, 25-47 Logic", "1-6, 14-24 Supply | 7-13, 25-46 Logic", "TB2 prints"),
            # The fan reports to MCU1, but no wire lets MCU1 command it.
            ("</svg>", f"{fan_command}</svg>", "MCU1 must be drawn to ['BELT_M', 'KCMD1', 'KCMD2', 'LED1', 'SCRP_M', 'WASH_V'] alone"),
            ('data-role="wire-route" data-from="MCU1" data-to="SCRP_M"', 'data-role="note"', "W-D02-59 is not drawn"),
            ('data-role="wire-route" data-from="MCU1" data-to="KCMD2"', 'data-role="note"', "W-D02-27 is not drawn"),
            # A brake or sensor wire left off the page. The shaft line between BELT_M and SPR_BRK is not a wire.
            ('data-role="wire-route" data-from="TB4" data-to="SPR_BRK"', 'data-role="note"', "W-D02-61 is not drawn"),
            ('data-role="wire-route" data-from="SPR_BRK" data-to="BELT_M"', 'data-role="note"', "W-D02-63 is not drawn"),
            ('data-role="wire-route" data-from="TEMP1" data-to="MCU1"', 'data-role="note"', "W-D02-64 is not drawn"),
            ('data-role="wire-route" data-from="FAN1" data-to="MCU1"', 'data-role="note"', "W-D02-67 is not drawn"),
            ("W-D02-64/65 | 22 AWG", "W-D02-64/66 | 22 AWG", "TEMP1 box lists W-D02-66"),
            # What the wash rules and runtime EDM read.
            ('data-role="wire-route" data-from="DIAL1" data-to="MCU1"', 'data-role="note"', "W-D02-71 is not drawn"),
            ('data-role="wire-route" data-from="MCU1" data-to="LED1"', 'data-role="note"', "W-D02-74 is not drawn"),
            ('data-role="wire-route" data-from="KEST1" data-to="MCU1"', 'data-role="note"', "W-D02-76 is not drawn"),
            ('data-role="wire-route" data-from="KSAFE1" data-to="MCU1"', 'data-role="note"', "W-D02-77 is not drawn"),
            ('data-role="wire-route" data-from="KWALK1" data-to="MCU1"', 'data-role="note"', "W-D02-78 is not drawn"),
            ('data-role="wire-route" data-from="KCMD1" data-to="MCU1"', 'data-role="note"', "W-D02-82 is not drawn"),
            ('data-role="wire-route" data-from="KCMD2" data-to="MCU1"', 'data-role="note"', "W-D02-83 is not drawn"),
        ):
            with self.subTest(message=message):
                self.assertEqual(svg.count(old), 1, old)
                with self.assertRaisesRegex(AssertionError, re.escape(message)):
                    _check_harness_drawing(svg.replace(old, new), manual)

        d06_manual = build_machine_manual("d06", REPO_ROOT, ctx=self.ctx)
        d06_svg = render_harness_or_linkage_svg(d06_manual)
        for old, new, message in (
            ("24V 03-&gt;32/45", "24V 03-&gt;32/01", "KEST1 box lists W-D06-01"),
            ("24V 03-&gt;32/45", "24V 01-&gt;32/45", "KEST1 box lists W-D06-01"),
            ("24V 45-&gt;64", "24V 01-&gt;64", "KWALK1 box lists W-D06-01"),
            ("KSAFE1 41/42", "KSAFE1 41/01", "RST1 box lists W-D06-01"),
        ):
            with self.subTest(machine="d06", message=message, old=old, new=new):
                self.assertEqual(d06_svg.count(old), 1, old)
                with self.assertRaisesRegex(AssertionError, re.escape(message)):
                    _check_harness_drawing(d06_svg.replace(old, new), d06_manual)

    def test_power_off_checks_name_the_terminals_of_each_contact(self) -> None:
        # Someone would follow these with a meter, so every terminal pair has to match the wire list.
        contacts = [(f"CH{ch}_{kind}_IN", f"CH{ch}_{kind}_OUT") for ch in (1, 2) for kind in ("NC", "NO")]
        contacts += [("AUX_NC_IN", "AUX_NC_OUT"), ("AUX_NO_IN", "AUX_NO_OUT"), ("NO_IN", "NO_OUT"), ("11", "12"), ("21", "22"), ("33", "34"), ("A1", "A2")]
        aux_contacts = [("41", "42"), ("51", "52")]
        pairs_checked = {}
        for machine_id, estop in ESTOP_SWITCH.items():
            manual = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)
            gates = " ".join(f"{g['instrument']} {g['check_procedure']}" for g in manual["pre_power_safety_gates"])
            into = {(w["to_component"], w["to_terminal"]): w["via_terminal_block"] for w in manual["wiring_harness"]}
            out_of = {(w["from_component"], w["from_terminal"]): w["via_terminal_block"] for w in manual["wiring_harness"]}
            pairs = [
                (into[part, enter], out_of[part, leave])
                for part in ("OCC1", estop, "RST1", "WKEY1", "STOW1", "KCMD1", "KCMD2") for enter, leave in contacts
                if (part, enter) in into
            ] + [
                (into[part, enter], out_of[part, leave])
                for part in ("KEST1", "KSAFE1", "KWALK1") for enter, leave in aux_contacts
                if (part, enter) in into
            ]
            for enter, leave in pairs:
                with self.subTest(machine=machine_id, enter=enter, leave=leave):
                    self.assertRegex(gates, rf"{enter}(-| to ){leave.split(':')[1]}\b")
            pairs_checked[machine_id] = len(pairs)
        self.assertEqual(pairs_checked, {"d01": 13, "d02": 20, "d03": 17, "d04": 13, "d06": 21})

    def test_the_power_off_check_covers_every_controller_wire(self) -> None:
        def listed(text: str) -> set[int]:
            return {n for first, last in re.findall(r"(\d+)(?:-(\d+))?", text) for n in range(int(first), int(last or first) + 1)}

        for machine_id in ESTOP_SWITCH:
            manual = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)
            [gate] = [g for g in manual["pre_power_safety_gates"] if g["title"] == "MCU1 Can Read the Relays but Not Switch Them"]
            [(read, relays, left_out)] = re.findall(
                r"signal terminal \(TB2:([-\d, ]+)\) .* safety contacts of ([\w, ]+)\. Leave out TB2:([-\d, ]+), which", gate["check_procedure"])
            [status] = re.findall(r"Y32, NC aux and KCMD1/KCMD2 NO EDM status outputs reach MCU1 at TB2:([-\d, ]+) and", gate["pass_criterion"])
            at: dict[str, set[int]] = {"supply": set(), "status": set(), "signal": set()}
            for wire in manual["wiring_harness"]:
                ends = {wire["from_component"], wire["to_component"]}
                if "MCU1" in ends:
                    is_status = wire["from_terminal"] in ("Y32", "42", "52") or (
                        wire["from_component"] in ("KCMD1", "KCMD2") and wire["from_terminal"] == "34"
                    )
                    kind = "supply" if "PSU1" in ends else "status" if is_status else "signal"
                    block, number = wire["via_terminal_block"].split(":")
                    self.assertEqual(block, "TB2", wire["wire_id"])
                    at[kind].add(int(number))
            with self.subTest(machine=machine_id):
                self.assertIn("With F4 removed", gate["check_procedure"])
                self.assertIn("Re-seat F4 afterward.", gate["check_procedure"])
                self.assertEqual((listed(read), listed(left_out), listed(status)), (at["signal"] | at["status"], at["supply"], at["status"]))
                self.assertEqual(set(re.findall(r"\w+1\b", relays)), {"KEST1", "KSAFE1"} | ({"KWALK1"} if machine_id in ("d02", "d06") else set()))
        # D03 PPG-D03-03 must remove/re-seat F4 for TB2 STOW1 aux checks and distinguish landed (>1 kOhm) vs lifted (>1 MOhm).
        d03_manual = build_machine_manual("d03", REPO_ROOT, ctx=self.ctx)
        [ppg03] = [g for g in d03_manual["pre_power_safety_gates"] if g["gate_id"] == "PPG-D03-03"]
        self.assertIn("With F4 temporarily removed for the TB2 STOW1 auxiliary checks", ppg03["check_procedure"])
        self.assertIn("STOW1:AUX_NO (TB2:18 to 33: > 1 kOhm landed at TB2", ppg03["check_procedure"])
        self.assertIn("> 1 MOhm with its TB2 wires lifted", ppg03["check_procedure"])
        self.assertIn("re-seat F4", ppg03["check_procedure"])
        self.assertIn("opens STOW1:AUX_NC (> 1 kOhm landed at TB2; > 1 MOhm with its TB2 wires lifted)", ppg03["pass_criterion"])
        self.assertIn("closes STOW1:AUX_NO (< 1.0 Ohm)", ppg03["pass_criterion"])

    def test_relay_gate_removes_f4_and_d03_stow_linkage_matches_harness(self) -> None:
        # PPG-*-06 must instruct removing F4 before checking relay NC aux & KCMD NO EDM contacts against TB3.
        for machine_id in ESTOP_SWITCH:
            manual = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)
            [ppg06] = [g for g in manual["pre_power_safety_gates"] if g["gate_id"] == f"PPG-{machine_id.upper()}-06"]
            with self.subTest(machine=machine_id):
                self.assertIn("With F4 temporarily removed", ppg06["check_procedure"])
                self.assertIn("re-seat F4", ppg06["check_procedure"])
                self.assertIn("forcibly-guided NO EDM contacts of KCMD1", ppg06["check_procedure"])
                self.assertIn("KCMD2", ppg06["check_procedure"])
                self.assertIn("> 1 kOhm landed at TB2", ppg06["pass_criterion"])
                self.assertIn("> 1 MOhm with its TB2 wires lifted", ppg06["pass_criterion"])

        # LK-D03-02 must derive STOW1 Ch1/Ch2 terminal pairs from the D03 harness (never drift onto RST1's TB3:15).
        d03_manual = build_machine_manual("d03", REPO_ROOT, ctx=self.ctx)
        wires = d03_manual["wiring_harness"]
        into = {(w["to_component"], w["to_terminal"]): w["via_terminal_block"] for w in wires}
        out_of = {(w["from_component"], w["from_terminal"]): w["via_terminal_block"] for w in wires}
        ch1 = f"{into['STOW1', 'CH1_NC_IN']} to {out_of['STOW1', 'CH1_NC_OUT'].split(':')[1]}"
        ch2 = f"{into['STOW1', 'CH2_NC_IN']} to {out_of['STOW1', 'CH2_NC_OUT'].split(':')[1]}"
        [lk02] = [lk for lk in d03_manual["mechanical_linkages"] if lk["linkage_id"] == "LK-D03-02"]
        self.assertEqual((ch1, ch2), ("TB3:16 to 3", "TB3:17 to 6"))
        self.assertIn(f"both {ch1} and {ch2}.", lk02["verification_note"])
        self.assertNotIn("TB3:15", lk02["verification_note"])

    def test_status_wires_share_their_relays_fuse_and_one_return(self) -> None:
        for machine_id in ESTOP_SWITCH:
            wires = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)["wiring_harness"]
            feeds = {w["to_component"]: w["fuse_id"] for w in wires if w["to_terminal"] == "A1"}
            status = {w["from_component"]: w["fuse_id"] for w in wires if w["from_terminal"] == "Y32"}
            [back] = [w for w in wires if w["from_terminal"] == "STAT_0V"]
            with self.subTest(machine=machine_id):
                self.assertEqual(status, {relay: feeds[relay] for relay in status})
                self.assertAlmostEqual(
                    back["circuit_max_current_a"],
                    sum(
                        w["circuit_max_current_a"]
                        for w in wires
                        if w["from_terminal"] in ("Y32", "42", "52", "AUX_NC_OUT", "AUX_NO_OUT")
                        or (w["from_component"] in ("KCMD1", "KCMD2") and w["from_terminal"] == "34")
                    ),
                )

    def test_every_panel_part_has_a_mounting_step(self) -> None:
        panel = {"RST1", "WKEY1", "DIAL1", "LED1"}
        for machine_id in ESTOP_SWITCH:
            manual = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)
            wired = {w[end] for w in manual["wiring_harness"] for end in ("from_component", "to_component")}
            steps = " ".join(step for stage in manual["assembly_stages"] for step in stage["instructions"])
            mounted = {part for sentence in steps.split(". ") if sentence.startswith("Mount ") for part in re.findall(r"\b[A-Z]+1\b", sentence)}
            with self.subTest(machine=machine_id):
                self.assertEqual(mounted & panel, wired & panel)

    def test_every_fold_switch_wire_goes_round_the_hinge(self) -> None:
        manual = build_machine_manual("d03", REPO_ROOT, ctx=self.ctx)
        [(count, wires)] = re.findall(
            r"Route the (\w+) STOW1 hinge wires \(W-D03-([\d, and]+)\)", " ".join(step for s in manual["assembly_stages"] for step in s["instructions"]))
        at_switch = {int(w["wire_id"][-2:]) for w in manual["wiring_harness"] if "STOW1" in (w["from_component"], w["to_component"])}
        self.assertEqual((count, {int(n) for n in re.findall(r"\d+", wires)}), ("eight", at_switch))
        self.assertEqual(len(at_switch), 8)

    def test_terminal_labels_name_the_wires_on_them(self) -> None:
        # Someone would wire the strips from these labels, so each printed route has to be a real wire.
        routes_checked = {}
        for machine_id in ESTOP_SWITCH:
            manual = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)
            wires = {
                w["wire_id"]: f"{w['from_component']}:{w['from_terminal']} -> {w['to_component']}:{w['to_terminal']}"
                for w in manual["wiring_harness"]
            }
            terminals = [t for block in manual["terminal_blocks"] for t in block["terminals"]]
            printed = [
                (route, [wires[wire_id] for wire_id in t["connected_wires"]])
                for t in terminals for route in re.findall(r"\((\w+:\w+ -> \w+:\w+)", t["signal"])
            ]
            for route, on_terminal in printed:
                with self.subTest(machine=machine_id, route=route):
                    self.assertIn(route, on_terminal)
            routes_checked[machine_id] = len(printed)
            self.assertEqual(len(printed), sum(t["terminal"].startswith("TB3:") for t in terminals))
        self.assertEqual(routes_checked, {"d01": 15, "d02": 24, "d03": 17, "d04": 15, "d06": 26})

    def test_miswired_relay_loops_and_feeds_are_named(self) -> None:
        d02 = build_machine_manual("d02", REPO_ROOT, ctx=self.ctx)
        for message, changes in (
            # E-stop, reset and series command-block contacts jumpered out or bypassed.
            ("loop KEST1:S11 must run", {"W-D02-35": {"to": "KEST1:S12"}}),
            ("loop KEST1:S21 must run", {"W-D02-37": {"to": "KEST1:S22"}}),
            ("loop KEST1:S33 must run", {"W-D02-39": {"to": "KEST1:S34"}}),
            ("loop KSAFE1:Y1 must run", {"W-D02-29": {"to": "KSAFE1:Y2"}}),
            ("loop KSAFE1:Y1 must run", {"W-D02-30": {"to": "KSAFE1:Y2"}}),  # bypasses KCMD2!
            ("loop KWALK1:Y1 must run", {"W-D02-51": {"to": "KWALK1:Y2"}}),
            ("loop KWALK1:Y1 must run", {"W-D02-52": {"to": "KWALK1:Y2"}}),  # bypasses KCMD2!
            ("KCMD2:A1 must be fed by ['MCU1:CMD_ANY2'] alone", {"W-D02-27": {"from": "MCU1:CMD_ANY"}}),
            # KSAFE1 skips the pad, KEST1 or the walk key.
            ("loop KSAFE1:S11 must run", {"W-D02-09": {"to": "KEST1:23"}}),
            ("loop KSAFE1:S21 must run", {"W-D02-13": {"to": "WKEY1:CH2_NC_IN"}}),
            ("loop KSAFE1:S11 must run", {"W-D02-41": {"to": "KSAFE1:S12"}}),
            # KWALK1 skips the walk key, or shares the contact KSAFE1 watches.
            ("loop KWALK1:S11 must run", {"W-D02-46": {"to": "KWALK1:S12"}}),
            ("(got OCC1:CH1_NC_IN -> KEST1:23 -> WKEY1:CH1_NC_IN -> branch)", {"W-D02-46": {"to": "WKEY1:CH1_NC_IN"}}),
            # The two E-stop channels are crossed, a loop is left open, and a start loop uses the wrong contact.
            ("loop KEST1:S11 must run", {"W-D02-36": {"to": "KEST1:S22"}, "W-D02-38": {"to": "KEST1:S12"}}),
            ("(got WKEY1:CH1_NO_IN -> open)", {"W-D02-47": {"from": "WKEY1:SPARE"}}),
            ("(got KCMD1:14)", {"W-D02-29": {"to": "KCMD1:14"}}),
            # A relay or the belt is fed from ahead of the E-stop.
            ("KEST1:13 must be fed by ['PSU1:+24V'] alone", {"W-D02-03": {"from": "PSU1:+24V_BUS"}}),
            ("KSAFE1:13/23/33/43 must be fed by ['KEST1:14'] alone", {"W-D02-32": {"from": "PSU1:+24V"}}),
            ("KWALK1:13/23 must be fed by ['KEST1:14'] alone", {"W-D02-43": {"from": "PSU1:+24V"}}),
            ("KWALK1:A1 must be fed by ['KEST1:14'] alone", {"W-D02-44": {"from": "PSU1:+24V_BUS"}}),
            ("BELT_M:+24V must be fed by ['KSAFE1:14', 'KWALK1:14'] alone", {"W-D02-50": {"from": "KEST1:14"}}),
            ("SCRP_M:+24V must be fed by ['KSAFE1:24'] alone", {"W-D02-17": {"from": "PSU1:+24V"}}),
            # An added wire skips a switch or relay while every listed wire stays in place, whichever end is listed first.
            ("(got PAW1:CH1_NC_IN -> branch)", {"W-D02-85": {"from": "KEST1:S11", "to": "KEST1:S12", "via": "TB3:25"}}),
            ("(got PAW1:CH1_NC_IN -> branch)", {"W-D02-85": {"from": "KEST1:S12", "to": "KEST1:S11", "via": "TB3:25"}}),
            ("(got OCC1:CH1_NC_IN -> KEST1:23 -> branch)", {"W-D02-85": {"from": "KSAFE1:S12", "to": "OCC1:CH1_NC_OUT", "via": "TB3:25"}}),
            ("(got RST1:NO_IN -> KEST1:S34 -> branch)", {"W-D02-85": {"from": "PSU1:+24V_BUS", "to": "KEST1:S34", "via": "TB3:25"}}),
            ("(got KCMD1:11 -> branch)", {"W-D02-85": {"from": "KSAFE1:Y1", "to": "KCMD2:11", "via": "TB3:25"}}),  # parallel KCMD1/2!
            ("PSU1:+24V must feed ['KEST1:13'] alone", {"W-D02-85": {"from": "PSU1:+24V", "to": "KSAFE1:14", "via": "TB2:48"}}),
            ("PSU1:+24V must feed ['KEST1:13'] alone", {"W-D02-85": {"from": "KSAFE1:14", "to": "PSU1:+24V", "via": "TB2:48"}}),
            ("KEST1:14 must feed", {"W-D02-85": {"from": "KWALK1:14", "to": "KEST1:14", "via": "TB2:48"}}),
            ("nothing calls for a wire from FAN1:PWM to SCRP_M:TACH",
             {"W-D02-85": {"from": "FAN1:PWM", "to": "SCRP_M:TACH", "via": "TB2:48"}}),
            # Two wires on one terminal are joined, so this shorts out an E-stop contact.
            ("TB3:10 joins separate wires ['W-D02-35', 'W-D02-36']", {"W-D02-36": {"via": "TB3:10"}}),
            # A command is missing, swapped with another, or sent to two loads.
            ("SCRP_M:EN must be fed by ['MCU1:OPTO_TX2'] alone (got [])", {"W-D02-59": {"to": "SCRP_M:SPARE"}}),
            ("SCRP_M:EN must be fed by ['MCU1:OPTO_TX2'] alone", {"W-D02-59": {"to": "WASH_V:EN"}, "W-D02-60": {"to": "SCRP_M:EN"}}),
            ("WASH_V:EN must be fed by ['MCU1:OPTO_TX3'] alone",
             {"W-D02-85": {"from": "MCU1:OPTO_TX2", "to": "WASH_V:EN", "via": "TB2:48"}}),
            # The brake shares the belt's feed, so charge in the motor could hold it open. Listed as a wire, a jumper and a bridge.
            ("SPR_BRK:+24V must be fed by ['KSAFE1:44', 'KWALK1:24'] alone", {"W-D02-61": {"from": "KSAFE1:14"}}),
            ("SPR_BRK:+24V must be fed by ['KSAFE1:44', 'KWALK1:24'] alone", {"W-D02-62": {"from": "KWALK1:14"}}),
            ("BELT_M:+24V must be fed by ['KSAFE1:14', 'KWALK1:14'] alone",
             {"W-D02-85": {"from": "BELT_M:+24V", "to": "SPR_BRK:+24V", "via": "TB2:48"}}),
            ("TB4:1 joins separate wires ['W-D02-15', 'W-D02-50', 'W-D02-61']", {"W-D02-61": {"via": "TB4:1"}}),
            # The brake skips a relay, or skips BELT_M and stays released while the belt is stopped.
            ("SPR_BRK:+24V must be fed by ['KSAFE1:44', 'KWALK1:24'] alone", {"W-D02-62": {"from": "KEST1:14"}}),
            ("SPR_BRK:+24V must be fed by ['KSAFE1:44', 'KWALK1:24'] alone (got ['KSAFE1:44'])", {"W-D02-62": {"to": "SPR_BRK:SPARE"}}),
            ("BELT_M:BRK_OUT must be fed by ['SPR_BRK:0V'] alone (got [])", {"W-D02-63": {"to": "TB4:0V_COMB_BAR"}}),
            # Sensor wires that are missing, swapped, or lead to a relay, a load or the fan's own supply.
            ("MCU1:TEMP_IN must be fed by ['TEMP1:SIG'] alone (got [])", {"W-D02-64": {"to": "MCU1:SPARE"}}),
            ("MCU1:TEMP_IN must be fed by ['TEMP1:SIG'] alone",
             {"W-D02-64": {"to": "MCU1:DP_IN"}, "W-D02-69": {"to": "MCU1:TEMP_IN"}}),
            ("MCU1:TACH_IN must be fed by ['FAN1:TACH'] alone", {"W-D02-67": {"from": "FAN1:0V"}}),
            ("MCU1:TACH_24V must be fed by ['PSU1:+24V_LPS'] alone", {"W-D02-66": {"from": "PSU1:+24V_BUS"}}),
            ("MCU1:DP_0V must be fed by ['DP1:NC_IN'] alone", {"W-D02-68": {"from": "PSU1:0V"}}),
            ("(got KCMD1:11 -> KCMD2:11 -> KSAFE1:Y2 -> branch)", {"W-D02-69": {"to": "KSAFE1:Y2"}}),
            ("DP1:NC_OUT must feed ['MCU1:DP_IN'] alone", {"W-D02-85": {"from": "DP1:NC_OUT", "to": "SCRP_M:SPARE", "via": "TB2:48"}}),
            # What the wash rules and runtime EDM read: Y32, NC aux, and KCMD1/KCMD2 NO EDM contacts.
            ("KCMD1:33 must be fed by ['PSU1:+24V_LPS'] alone", {"W-D02-57": {"from": "KEST1:14"}}),
            ("KCMD2:33 must be fed by ['PSU1:+24V_LPS'] alone", {"W-D02-58": {"from": "KEST1:14"}}),
            ("MCU1:KEST_IN must be fed by ['KEST1:Y32'] alone (got ['KSAFE1:Y32'])", {"W-D02-76": {"from": "KSAFE1:Y32"}}),
            ("MCU1:KSAFE_IN must be fed by ['KSAFE1:Y32'] alone (got ['KWALK1:Y32'])", {"W-D02-77": {"from": "KWALK1:Y32"}}),
            ("W-D02-78: MCU1 wire MUST NOT connect to KSAFE1/STO components or TB3, except to read a status output",
             {"W-D02-78": {"from": "KWALK1:14"}}),
            ("MCU1:KEST_NC_IN must be fed by ['KEST1:42'] alone (got ['KSAFE1:52'])", {"W-D02-79": {"from": "KSAFE1:52"}}),
            ("MCU1:KSAFE_NC_IN must be fed by ['KSAFE1:52'] alone (got ['KWALK1:42'])", {"W-D02-80": {"from": "KWALK1:42"}}),
            ("MCU1:KWALK_NC_IN must be fed by ['KWALK1:42'] alone (got ['KEST1:42'])", {"W-D02-81": {"from": "KEST1:42"}}),
            ("MCU1:KCMD1_NO_IN must be fed by ['KCMD1:34'] alone (got ['KCMD2:34'])", {"W-D02-82": {"from": "KCMD2:34"}}),
            ("MCU1:KCMD2_NO_IN must be fed by ['KCMD2:34'] alone (got ['KCMD1:34'])", {"W-D02-83": {"from": "KCMD1:34"}}),
            ("MCU1:STAT_0V must return solely to PSU1:0V_BUS", {"W-D02-84": {"from": "MCU1:SPARE_0V"}}),
            # The pulsed speed signal lands on the steady enable input, and the dial's wires are swapped.
            ("BELT_M:EN must be fed by ['MCU1:OPTO_TX_PAIR'] alone (got ['MCU1:SPEED_TX'])",
             {"W-D02-24": {"to": "BELT_M:SPEED_IN"}, "W-D02-70": {"to": "BELT_M:EN"}}),
            ("MCU1:DIAL_5V must be fed by ['DIAL1:TOP'] alone (got ['DIAL1:WIPER'])",
             {"W-D02-71": {"to": "MCU1:DIAL_IN"}, "W-D02-72": {"to": "MCU1:DIAL_5V"}}),
        ):
            with self.subTest(message=message, changes=changes):
                self.assert_wires_rejected(d02, message, changes)

        # The machines without a walk key. D03 has its fold switch in the KSAFE1 loop.
        cases = (
            ("d01", "loop KEST1:S11 must run", {"W-D01-33": {"to": "KEST1:S12"}}),
            ("d01", "loop KSAFE1:S11 must run", {"W-D01-10": {"to": "KSAFE1:S12"}}),
            ("d01", "KSAFE1:13/23 must be fed by ['KEST1:14'] alone", {"W-D01-30": {"from": "PSU1:+24V"}}),
            ("d01", "loop KSAFE1:Y1 must run", {"W-D01-28": {"to": "KSAFE1:Y2"}}),
            ("d04", "loop KEST1:S33 must run", {"W-D04-37": {"to": "KEST1:S34"}}),
            ("d04", "loop KSAFE1:Y1 must run", {"W-D04-27": {"to": "KSAFE1:Y2"}}),
            ("d04", "LED1:+5V must be fed by ['MCU1:LED_OUT'] alone", {"W-D04-46": {"from": "MCU1:CMD_ANY"}}),
            ("d03", "loop KSAFE1:S21 must run", {"W-D03-13": {"to": "KSAFE1:S22"}}),
            ("d03", "loop KSAFE1:Y1 must run", {"W-D03-27": {"to": "KSAFE1:Y2"}}),
            ("d03", "(got OCC1:CH1_NC_IN -> KEST1:23 -> KSAFE1:S12)",
             {"W-D03-39": {"to": "KSAFE1:S12"}, "W-D03-11": {"to": "KSAFE1:SPARE"}}),
            ("d03", "(got OCC1:CH2_NC_IN -> STOW1:CH2_NC_IN -> KSAFE1:S22)",
             {"W-D03-13": {"to": "STOW1:CH2_NC_IN"}, "W-D03-40": {"to": "STOW1:SPARE"}}),
            ("d03", "loop KEST1:S11 must run PAW1:CH1_NC_IN -> KEST1:S12", {"W-D03-33": {"to": "KEST1:S12"}}),
            ("d03", "loop KEST1:S33 must run RST1:NO_IN -> KEST1:S34", {"W-D03-37": {"to": "KEST1:S34"}}),
            ("d03", "KSAFE1:13/23 must be fed by ['KEST1:14'] alone", {"W-D03-30": {"from": "PSU1:+24V"}}),
            ("d03", "GATE_M:EN must be fed by ['MCU1:OPTO_TX'] alone", {"W-D03-47": {"to": "GATE_M:EN"}}),
            ("d03", "TB3:3 joins separate wires ['W-D03-11', 'W-D03-39']", {"W-D03-39": {"via": "TB3:3"}}),
            ("d01", "WASH_V:EN must be fed by ['MCU1:OPTO_TX2'] alone", {"W-D01-43": {"from": "MCU1:OPTO_TX"}}),
            ("d01", "MCU1:TEMP_IN must be fed by ['TEMP1:SIG'] alone (got [])", {"W-D01-44": {"to": "MCU1:SPARE"}}),
            ("d01", "MCU1:TACH_IN must be fed by ['FAN1:TACH'] alone (got [])", {"W-D01-47": {"to": "MCU1:SPARE"}}),
            ("d01", "LED1:+5V must be fed by ['MCU1:LED_OUT'] alone", {"W-D01-48": {"from": "MCU1:CMD_ANY"}}),
            ("d03", "MCU1:TEMP_IN must be fed by ['TEMP1:SIG'] alone (got [])", {"W-D03-48": {"to": "MCU1:SPARE"}}),
            # D03's third and fourth fold contacts are fed from a relay, swapped, or MCU1 taps a safety channel instead.
            ("d03", "STOW1:AUX_NC_IN must be fed by ['PSU1:+24V'] alone (got ['KEST1:14'])", {"W-D03-41": {"from": "KEST1:14"}}),
            ("d03", "STOW1:AUX_NO_IN must be fed by ['PSU1:+24V'] alone (got ['KEST1:14'])", {"W-D03-42": {"from": "KEST1:14"}}),
            ("d03", "W-D03-56: MCU1 wire MUST NOT connect to KSAFE1/STO components or TB3, except to read a status output",
             {"W-D03-56": {"from": "STOW1:CH1_NC_OUT"}}),
            ("d03", "MCU1:STOW_UP_IN must be fed by ['STOW1:AUX_NO_OUT'] alone (got ['STOW1:AUX_NC_OUT'])",
             {"W-D03-57": {"from": "STOW1:AUX_NC_OUT"}}),
            ("d01", "MCU1:STAT_0V must return solely to PSU1:0V", {"W-D01-56": {"from": "MCU1:SPARE_0V"}}),
            ("d04", "MCU1:TEMP_0V must be fed by ['TEMP1:0V'] alone (got [])", {"W-D04-45": {"to": "MCU1:SPARE"}}),
            ("d04", "WASH_V:EN must be fed by ['MCU1:OPTO_TX2'] alone", {"W-D04-43": {"from": "MCU1:OPTO_TX"}}),
            ("d04", "MCU1:KCMD1_NO_IN must be fed by ['KCMD1:34'] alone (got ['KCMD2:34'])", {"W-D04-52": {"from": "KCMD2:34"}}),
            # D06 dual-rail 48 V / 24 V commercial tunnel fail-closed harness checks:
            ("d06", "loop KEST1:S11 must run", {"W-D06-35": {"to": "KEST1:S12"}}),
            ("d06", "loop KEST1:S33 must run", {"W-D06-39": {"to": "KEST1:S34"}}),
            ("d06", "loop KSAFE1:S33 must run", {"W-D06-41": {"to": "KSAFE1:S34"}}),
            # RST1 Block 1 / Block 2 cross-coupling must fail closed:
            ("d06", "loop KEST1:S33 must run RST1:CH1_NO_IN -> KEST1:S34", {"W-D06-39": {"to": "RST1:CH2_NO_IN"}}),
            ("d06", "loop KSAFE1:Y1 must run", {"W-D06-30": {"to": "KSAFE1:Y2"}}),
            ("d06", "loop KWALK1:Y1 must run", {"W-D06-54": {"to": "KWALK1:Y2"}}),
            # KEST1 48 V / 24 V pole swap & galvanic rail mixing must fail closed:
            ("d06", "mixes 48 V conveyor rail with non-48 V endpoint", {"W-D06-03": {"to": "KEST1:13"}}),
            ("d06", "mixes 48 V conveyor rail with non-48 V endpoint", {"W-D06-87": {"from": "TB4:0V_24V_COMB_BAR"}}),
            ("d06", "MCU1:STAT_0V must return solely to PSU1:0V_BUS", {"W-D06-85": {"to": "PSU1:0V"}}),
            # Open-circuited 24 V SPR_BRK return loop & shared 48 V/24 V brake terminal must fail closed:
            ("d06", "SPR_BRK:+24V must be fed by ['KSAFE1:44', 'KWALK1:24'] alone", {"W-D06-63": {"from": "KSAFE1:24"}}),
            ("d06", "must stay isolated from 24 V / mains terminals", {"W-D06-63": {"via": "TB4:1"}}),
            ("d06", "CONV_M:BRK_OUT must be fed by ['SPR_BRK:0V'] alone (got [])", {"W-D06-65": {"to": "TB4:0V_24V_COMB_BAR"}}),
            ("d06", "CONV_M:BRK_OUT_0V must return solely to TB4:0V_24V_COMB_BAR", {"W-D06-66": {"to": "PSU1:0V"}}),
            ("d06", "W-D06-24: MCU1 wire MUST NOT connect to KSAFE1/STO components or TB3", {"W-D06-24": {"via": "TB3:1"}}),
            ("d06", "W-D06-24: MCU1 wire MUST NOT connect to KSAFE1/STO components or TB3", {"W-D06-24": {"to": "KSAFE1:A1"}}),
            ("d06", "MCU1 wires must land strictly on TB2", {"W-D06-24": {"via": "TB4:10"}}),
            ("d06", "TB1 must hold AC mains wires exclusively", {"W-D06-03": {"via": "TB1:1"}}),
            ("d06", "TB3 must hold dual-channel safety loops exclusively", {"W-D06-05": {"via": "TB3:1"}}),
            ("d06", "MCU1:KSAFE_NC_IN must be fed by ['KSAFE1:52'] alone (got ['KWALK1:42'])", {"W-D06-81": {"from": "KWALK1:42"}}),
            ("d06", "MCU1:KCMD1_NO_IN must be fed by ['KCMD1:34'] alone (got ['KCMD2:34'])", {"W-D06-83": {"from": "KCMD2:34"}}),
            ("d06", "CONV_M:EN must be fed by ['MCU1:OPTO_TX_PAIR'] alone (got ['MCU1:SPEED_TX'])",
             {"W-D06-24": {"to": "CONV_M:SPEED_IN"}, "W-D06-71": {"to": "CONV_M:EN"}}),
            ("d06", "MCU1:DIAL_5V must be fed by ['DIAL1:TOP'] alone (got ['DIAL1:WIPER'])",
             {"W-D06-72": {"to": "MCU1:DIAL_IN"}, "W-D06-73": {"to": "MCU1:DIAL_5V"}}),
            ("d06", "UVC_H power feed MUST originate strictly downstream of TFUSE1", {"W-D06-20": {"from": "KSAFE1:34"}}),
            ("d06", "TFUSE1 upstream (['TB4:5']) and downstream (['TB4:5']) terminals must be non-empty and disjoint",
             {"W-D06-20": {"via": "TB4:5"}}),
            ("d06", "must stay isolated from 24 V / mains terminals", {"W-D06-15": {"via": "TB4:3"}}),
            ("d06", "must stay isolated from 24 V / mains terminals", {"W-D06-86": {"via": "TB2:1"}}),
            ("d06", "must form a contiguous DIN-barriered bank separate from 24 V/logic",
             {"W-D06-86": {"via": "TB2:10"}, "W-D06-25": {"via": "TB2:46"}}),
            ("d06", "TB4 must hold STO-switched actuator/TFUSE1/SPR_BRK wires exclusively",
             {"W-D06-03": {"via": "TB4:10"}, "W-D06-66": {"via": "TB2:1"}}),
            ("d06", "self-looping wire on PSU1:0V_48V", {"W-D06-87": {"from": "PSU1:0V_48V"}}),
            ("d06", "CONV_M:0V_48V must return solely to TB4:0V_48V_RETURN",
             {"W-D06-16": {"from": "TB4:0V_48V_RETURN", "to": "PSU1:0V_48V"}}),
            ("d06", "TB4:0V_24V_COMB_BAR must connect back to PSU1:0V",
             {"W-D06-04": {"from": "PSU1:0V_BUS", "to": "PSU1:0V"}}),
            # Exact AC mains & coil-return topology must reject AC->SELV bridge, misrouting, and duplicates:
            ("d06", "nothing calls for a wire from AC_GFCI:L to PSU1:0V",
             {"W-D06-01": {"to": "PSU1:0V"}}),
            ("d06", "nothing calls for a wire from KCMD1:A2 to PSU1:0V_BUS",
             {"W-D06-26": {"to": "PSU1:0V_BUS"}}),
            ("d06", "duplicate AC mains wire",
             {"W-D06-01": {"from": "AC_GFCI:N", "to": "PSU1:AC-N"}}),
            ("d06", "duplicate 0 V / coil return wire",
             {"W-D06-26": {"from": "KCMD2:A2", "to": "MCU1:CMD_0V2"}}),
        )
        manuals = {mid: build_machine_manual(mid, REPO_ROOT, ctx=self.ctx) for mid in ("d01", "d03", "d04", "d06")}
        for machine_id, message, changes in cases:
            with self.subTest(machine=machine_id, message=message):
                self.assert_wires_rejected(manuals[machine_id], message, changes)

        # Shared fuse_id conflict, fuse-domain exclusivity, source_artifacts, commercial stage & checklist checks must fail closed.
        d06_base = manuals["d06"]
        bad_fuse = copy.deepcopy(d06_base)
        bad_fuse["wiring_harness"][1]["fuse_rating_a"] = 8.0
        with self.assertRaisesRegex(SchemaValidationError, "conflicts with earlier"):
            validate_build_manual(bad_fuse, "d06", REPO_ROOT, ctx=self.ctx)
        bad_48v_fuse = copy.deepcopy(d06_base)
        w86 = next(w for w in bad_48v_fuse["wiring_harness"] if w["wire_id"] == "W-D06-86")
        w86["fuse_id"], w86["fuse_rating_a"] = "F2", 15.0
        with self.assertRaisesRegex(SchemaValidationError, "fuses F6/F11 must bind exclusively to 48 V conveyor wires"):
            validate_build_manual(bad_48v_fuse, "d06", REPO_ROOT, ctx=self.ctx)
        bad_f1_fuse = copy.deepcopy(d06_base)
        w07 = next(w for w in bad_f1_fuse["wiring_harness"] if w["wire_id"] == "W-D06-07")
        w07["fuse_id"], w07["fuse_rating_a"] = "F1", 10.0
        with self.assertRaisesRegex(SchemaValidationError, "fuse F1 must cover AC_GFCI<->PSU1 mains wires exclusively"):
            validate_build_manual(bad_f1_fuse, "d06", REPO_ROOT, ctx=self.ctx)
        bad_src = copy.deepcopy(d06_base)
        bad_src["source_artifacts"]["profile"] = "machines/d06/profile.json"
        with self.assertRaisesRegex(SchemaValidationError, "source_artifacts keys"):
            validate_build_manual(bad_src, "d06", REPO_ROOT, ctx=self.ctx)
        bad_res = copy.deepcopy(d06_base)
        bad_res["source_artifacts"]["dxf_pack"] = "machines/d06/dxf-pack.json"
        with self.assertRaisesRegex(SchemaValidationError, "must be None"):
            validate_build_manual(bad_res, "d06", REPO_ROOT, ctx=self.ctx)
        bad_dxf_stg = copy.deepcopy(d06_base)
        bad_dxf_stg["assembly_stages"][0]["dxf_plates"] = ["d02_belt_side_plate"]
        with self.assertRaisesRegex(SchemaValidationError, "must not declare residential DXF/STL plates"):
            validate_build_manual(bad_dxf_stg, "d06", REPO_ROOT, ctx=self.ctx)
        bad_chk = copy.deepcopy(d06_base)
        bad_chk["shop_checklist"][0]["metrics"][0]["limit"] = 40.0
        with self.assertRaisesRegex(SchemaValidationError, "D06 shop_checklist drifted"):
            validate_build_manual(bad_chk, "d06", REPO_ROOT, ctx=self.ctx)
        bad_d06_bom = copy.deepcopy(self.ctx["sub_boms"]["d06"])
        kest_row = next(r for r in bad_d06_bom["electrical_parts"] if "KEST1" in r["ids"])
        kest_row["rating"]["contacts_at"]["13-14"] = "24 V DC"
        with self.assertRaisesRegex(SchemaValidationError, "the harness needs KEST1 rated"):
            validate_build_manual(d06_base, "d06", REPO_ROOT, ctx={**self.ctx, "sub_boms": {**self.ctx["sub_boms"], "d06": bad_d06_bom}})

    def test_parts_list_must_carry_what_the_harness_needs(self) -> None:
        from dog_machines.build_manual import _check_parts_rated, _harness_needs

        def assert_rejected(
            needs: dict[str, dict[str, Any]],
            drawn: set[str],
            bom: dict[str, Any],
            machine_id: str,
            message: str,
        ) -> None:
            with self.subTest(machine=machine_id, message=message):
                with self.assertRaisesRegex(SchemaValidationError, re.escape(message)):
                    _check_parts_rated(needs, drawn, bom, f"machines/{machine_id}/build-manual.json")

        nudged = 0
        for machine_id in ("d01", "d02", "d03", "d04", "d06"):
            manual = build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)
            psu_w = (
                float(MACHINE_POWER_PROFILES_W[machine_id]["psu_rated_w"])
                if machine_id == "d06"
                else float(self.ctx["packs_all"][machine_id]["drive_and_safety_screening"]["psu_rated_power_w"])
            )
            needs = _harness_needs(machine_id, manual, psu_w)
            drawn = {c["id"] for c in self.ctx["safety_all"][machine_id]["components"]}
            bom = self.ctx["sub_boms"][machine_id]
            for n, row in enumerate(bom["electrical_parts"]):
                short = copy.deepcopy(bom)
                del short["electrical_parts"][n]
                assert_rejected(needs, drawn, short, machine_id, f"the parts list leaves out {sorted(row['ids'])}")
                # A change to any rating figure or voltage rail has to be caught. safety_wiring checks these three limits.
                for key in row["rating"].keys() - {"start_delay_ms", "trip_c", "grip_ms"}:
                    for name in row["rating"][key] if isinstance(row["rating"][key], dict) else [key]:
                        bad = copy.deepcopy(bom)
                        rating = bad["electrical_parts"][n]["rating"]
                        figures = rating[key] if isinstance(rating[key], dict) else rating
                        figures[name] = "12 V DC" if (name == "at" or key == "contacts_at") else figures[name] + 0.1
                        assert_rejected(needs, drawn, bad, machine_id, f"the harness needs {part_label(row['ids'])} rated")
                        nudged += 1
        self.assertEqual(nudged, 37 + 52 + 39 + 37 + 58)  # figures & per-contact voltage rails across D01-D04 and D06

        # A part nobody wired, and a harness that changes under the list (full validate_build_manual check).
        d02 = build_machine_manual("d02", REPO_ROOT, ctx=self.ctx)
        extra = copy.deepcopy(self.ctx["sub_boms"]["d02"])
        extra["electrical_parts"][5]["ids"].append("KEST2")
        with self.assertRaisesRegex(SchemaValidationError, re.escape("the parts list has no use for ['KEST2']")):
            validate_build_manual(d02, "d02", REPO_ROOT, ctx={**self.ctx, "sub_boms": {"d02": extra}})
        for wire in d02["wiring_harness"]:
            if "SCRP_M" in (wire["from_component"], wire["to_component"]) and wire["circuit_max_current_a"] == 2.5:
                wire["circuit_max_current_a"] = 3.0
        with self.assertRaisesRegex(SchemaValidationError, re.escape("the harness needs KSAFE1 rated")):
            validate_build_manual(d02, "d02", REPO_ROOT, ctx=self.ctx)

    def test_manuals_print_the_electrical_parts_list(self) -> None:
        for machine_id, lines in (
            ("d01", ("| `PSU1` | IEC Class II power supply with a 24 V DC SELV output | at least 10 A at 24 V DC | 1 |",)),
            ("d02", (
                "| `KEST1` | Dual-channel force-guided E-stop relay with a monitored manual start | "
                "3 NO + 1 NC contacts; at least 15 A on 13-14 at 24 V DC; status output for 0.01 A, on while the contacts are closed | 1 |",
                "| `DIAL1` | Walk speed dial, a 10 kΩ linear potentiometer with a 1.2 kΩ resistor at each end | — | 1 |",
                "| `SPR_BRK` | Spring-applied 8 N·m belt brake that needs power to release, with a varistor across its coil | "
                "draws at most 1.25 A at 24 V DC; grips within 31 ms of losing power | 1 |",
                "| `DP1` | Adjustable pressure switch across the carbon filter, with a contact that opens as the filter clogs | "
                "1 NC contact | 1 |",
                "- **Already in the weight estimate:** `PSU1`, `KSAFE1`, `FAN1` in `safety_sto_psu_and_blower_drive`; "
                "`TFUSE1` in `underdeck_warm_rinse_airknife_bar`; `BELT_M`, `SPR_BRK` in `soft_start_belt_rollers_and_drive`. "
                "The other parts here are not counted.",
            )),
            ("d03", ("| `STOW1` | Positive-opening 3NC+1NO fold switch at the deck hinge | 1 NO + 3 NC contacts | 1 |",)),
            ("d04", ("| `OCC1` | Set: sprung deck switches, each on an aluminum angle, with a pointed plunger, two NC contacts and an adjustable "
                     "spring: four under the potty dock and four under the belt, and one portal light beam with two safety outputs | "
                     "2 NC contacts; opens within 1 mm of travel at 0.4 kg (potty dock) or 0.6 kg (belt) more than the deck's own weight | 1 |",)),
            ("d06", (
                "| `PSU1` | 240 V AC industrial safety PSU with isolated 48 V DC and 24 V DC outputs | at least 20 A at 24 V DC and 10 A at 48 V DC | 1 |",
                "| `KEST1` | Dual-channel force-guided E-stop relay with a monitored manual start | 4 NO + 1 NC contacts; at least 9.4 A on 13-14 at 48 V DC, 15 A on 43-44 at 24 V DC; status output for 0.01 A, on while the contacts are closed | 1 |",
                "| `RST1` | Dual-NO reset button that springs back when released (separate contact blocks for KEST1 and KSAFE1) | 2 NO contacts | 1 |",
                "| `CONV_M` | 48 V washdown conveyor gearmotor with an enable input, a PWM speed input and an isolated 24 V dry-contact output that releases the brake while it runs | at least 1.9 A on BRK_OUT at 24 V DC; draws at most 7.5 A at 48 V DC | 1 |",
                "| `SPR_BRK` | Spring-applied 16 N·m conveyor brake that needs 24 V to release, with a varistor across its coil | "
                "draws at most 1.5 A at 24 V DC; grips within 31 ms of losing power | 1 |",
            )),
        ):
            manual = (REPO_ROOT / "docs" / f"{machine_id.upper()}_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
            section = manual.split("## Electrical Parts to Buy\n")[1].split("\n## ")[0].splitlines()
            printed = [line.split("`")[1] for line in section if line.startswith("| `")]
            with self.subTest(machine=machine_id):
                self.assertEqual(printed, [part_label(row["ids"]) for row in self.ctx["sub_boms"][machine_id]["electrical_parts"]])
                for line in lines:
                    self.assertIn(line, section)
        d05 = (REPO_ROOT / "docs" / "D05_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
        self.assertNotIn("Electrical Parts to Buy", d05)

    def test_docs_print_the_current_wire_counts(self) -> None:
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        claims = re.findall(r"`(D0\d)` `?(\d+)`?-Wire", readme)
        claims += [(wire_id[:3], count) for count, wire_id in re.findall(r"`(\d+)` point-to-point wires \(`W-(D0\d-\d+)`", readme)]
        claims += [(last[:3], str(int(last[-2:]))) for last in re.findall(r"`W-D0\d-01`–`W-(D0\d-\d+)`", readme)]
        table = readme.rsplit("| Wires in the manual |", 1)[1].split("\n\n")[0].splitlines()
        claims += zip(re.findall(r"D0\d", table[0]), re.findall(r"(\d+) \|", table[-1].split("|", 2)[2]))
        for machine_id in ESTOP_SWITCH:
            code = machine_id.upper()
            manual = (REPO_ROOT / "docs" / f"{code}_BUILD_AND_WIRING_MANUAL.md").read_text(encoding="utf-8")
            printed = [(code, count) for count in re.findall(r"(\d+)-Wire Harness", manual)] + [claim for claim in claims if claim[0] == code]
            count = str(len(build_machine_manual(machine_id, REPO_ROOT, ctx=self.ctx)["wiring_harness"]))
            with self.subTest(machine=machine_id):
                self.assertGreaterEqual(len(printed), 2)
                self.assertEqual(set(printed), {(code, count)})

    def test_drawings_print_the_peak_load_from_the_engineering_pack(self) -> None:
        for machine_id in tuple(m for m in RESIDENTIAL_MANUAL_MACHINES if m != "d05"):
            drive = self.ctx["packs_all"][machine_id]["drive_and_safety_screening"]
            svg = (REPO_ROOT / "docs" / "manuals" / f"{machine_id}_harness_diagram.svg").read_text(encoding="utf-8")
            printed = [(float(watts), float(percent)) for watts, percent in re.findall(r"Peak Load (?:&lt;= )?(\d+) W \(([\d.]+)%\)", svg)]
            peak = drive["concurrent_peak_power_w"]
            with self.subTest(machine=machine_id):
                self.assertEqual([watts for watts, _ in printed], [peak])
                self.assertAlmostEqual(printed[0][1], 100.0 * peak / drive["psu_rated_power_w"], delta=0.6)
        d06_svg = (REPO_ROOT / "docs" / "manuals" / "d06_harness_diagram.svg").read_text(encoding="utf-8")
        d06_printed = [(float(w), float(p)) for w, p in re.findall(r"Peak Load (\d+) W \(([\d.]+)%\)", d06_svg)]
        d06_wash_printed = [float(w) for w in re.findall(r"Wash (\d+) W", d06_svg)]
        d06_pwr = MACHINE_POWER_PROFILES_W["d06"]
        d06_peak = d06_pwr["standby_w"] + d06_pwr["fan_w"] + d06_pwr["walk_max_w"] + d06_pwr["belt_brake_w"]
        d06_wash = d06_pwr["standby_w"] + d06_pwr["fan_w"] + d06_pwr["wash_and_dry_w"]
        self.assertEqual([w for w, _ in d06_printed], [d06_peak])
        self.assertEqual(d06_wash_printed, [d06_wash])
        self.assertAlmostEqual(d06_printed[0][1], 100.0 * d06_peak / d06_pwr["psu_rated_w"], delta=0.2)

    def test_every_table_row_in_the_docs_fits_its_header(self) -> None:
        """A bare | inside a cell splits it, and GitHub then drops the last cells of the row."""
        torn = []
        for path in (REPO_ROOT / "README.md", *sorted((REPO_ROOT / "docs").glob("*.md"))):
            header = 0
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                cells = len(re.findall(r"(?<!\\)\|", line)) if line.startswith("|") else 0
                if header and cells and cells != header:
                    torn.append(f"{path.name}:{number}")
                header = cells and (header or cells)
        self.assertEqual(torn, [])

    def test_mcu_reaches_kcmd1_only_at_its_coil(self) -> None:
        d02 = build_machine_manual("d02", REPO_ROOT, ctx=self.ctx)
        for bad_term in ("11", "12", "21", "22"):
            self.assert_wires_rejected(d02, "MCU1 may reach KCMD1 only at its coil or EDM NO output", {"W-D02-25": {"to": f"KCMD1:{bad_term}"}})
            self.assert_wires_rejected(d02, "MCU1 may reach KCMD2 only at its coil or EDM NO output", {"W-D02-27": {"to": f"KCMD2:{bad_term}"}})
        for relay_terminal in ("KEST1:S34", "RST1:NO_OUT", "KWALK1:A1", "WKEY1:CH1_NO_OUT"):
            with self.subTest(relay_terminal=relay_terminal):
                self.assert_wires_rejected(
                    d02, "MCU1 wire MUST NOT connect to KSAFE1/STO components", {"W-D02-25": {"to": relay_terminal}})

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
