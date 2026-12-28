"""Unit tests for zero-software hardware safety netlists, FMEAs & SVG schematics (D01-D06)."""

from __future__ import annotations

import copy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.ledger import EXPECTED_MACHINE_IDS, validate_all_profiles
from dog_machines.safety_wiring import (
    RESTART_DWELL_MS,
    SAFETY_WIRING_SCHEMA,
    build_safety_wiring,
    render_safety_schematic_svg,
    validate_all_safety_wiring,
    validate_safety_wiring,
)
from dog_machines.schemas import SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


class TestSafetyWiring(unittest.TestCase):
    def test_all_six_safety_netlists_svgs_and_parity(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        netlists = validate_all_safety_wiring(REPO_ROOT)
        self.assertEqual(tuple(sorted(netlists.keys())), EXPECTED_MACHINE_IDS)

        for mid in EXPECTED_MACHINE_IDS:
            nl = netlists[mid]
            prof = profiles[mid]
            self.assertEqual(nl["schema"], SAFETY_WIRING_SCHEMA)
            self.assertEqual(nl["hardware_status"], "unmeasured")
            self.assertEqual(nl["bench_measurements"], [])
            self.assertGreaterEqual(len(nl["single_fault_fmea"]), 5)
            self.assertEqual(len(nl["ctp_traceability"]), 6)

            roles = {c["safety_role"] for c in nl["components"]}
            if prof["mechanics"]["electronics_required"]:
                # Review Focus #3: automated machines must have hardware_cutoff independent of MCU
                self.assertIn("hardware_cutoff", roles)
                self.assertIn("power_source", roles)
            else:
                # D05 zero-electronics passive machine must use passive_mechanical interlocks only
                self.assertIn("passive_mechanical", roles)
                self.assertNotIn("logic_non_safety", roles)

            svg_path = REPO_ROOT / nl["schematic_svg_path"]
            self.assertTrue(svg_path.exists(), f"Missing {svg_path}")
            svg_text = svg_path.read_text(encoding="utf-8")
            root = ET.fromstring(svg_text)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertIn("UNMEASURED", svg_text.upper())

    def test_rejects_measured_status_dangling_net_and_missing_hardware_cutoff(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        base = build_safety_wiring("d02", profiles["d02"])
        validate_safety_wiring(base, "d02", profiles["d02"])

        bad_measured = copy.deepcopy(base)
        bad_measured["hardware_status"] = "measured"
        with self.assertRaises(SchemaValidationError):
            validate_safety_wiring(bad_measured, "d02", profiles["d02"])

        bad_net = copy.deepcopy(base)
        bad_net["nets"][0]["to_id"] = "NONEXISTENT_COMP"
        with self.assertRaises(SchemaValidationError):
            validate_safety_wiring(bad_net, "d02", profiles["d02"])

        bad_no_cutoff = copy.deepcopy(base)
        for c in bad_no_cutoff["components"]:
            if c["safety_role"] == "hardware_cutoff":
                c["safety_role"] = "logic_non_safety"
        with self.assertRaises(SchemaValidationError):
            validate_safety_wiring(bad_no_cutoff, "d02", profiles["d02"])

        # Rendered SVG must escape special XML characters cleanly
        svg_xml = render_safety_schematic_svg(base)
        parsed = ET.fromstring(svg_xml)
        self.assertTrue(parsed.tag.endswith("svg"))

    def test_restart_dwell_and_estop_release_gap_are_declared(self) -> None:
        netlists = validate_all_safety_wiring(REPO_ROOT)
        for mid in ("d01", "d02", "d03", "d04"):
            with self.subTest(machine=mid):
                nl = netlists[mid]
                components = {c["id"]: c for c in nl["components"]}
                fmea = {row["fault_id"]: row for row in nl["single_fault_fmea"]}
                self.assertIn(f"healthy for {RESTART_DWELL_MS} ms", components["KSAFE1"]["spec"])
                self.assertIn(f">= {RESTART_DWELL_MS} ms", nl["ctp_traceability"][0]["target_criteria"])
                self.assertEqual(fmea[f"FMEA-{mid.upper()}-06"]["affected_components"], ["OCC1", "KSAFE1"])

                # Releasing a latching E-stop restarts the machine. D03 has no E-stop to release.
                estops = [c["id"] for c in components.values() if "latching e-stop" in c["spec"].lower()]
                gap = fmea.get(f"FMEA-{mid.upper()}-07")
                if mid == "d03":
                    self.assertEqual((estops, gap), ([], None))
                else:
                    self.assertEqual(gap["affected_components"], [*estops, "KSAFE1"])
                    self.assertEqual(gap["residual_risk"], "open_design_gap")

        # The D06 simulation latches every trip, so its netlist makes no dwell claim.
        self.assertNotIn("1000 ms", str(netlists["d06"]))

    def test_enforces_mcu_isolation_ungated_actuator_and_passive_links(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        base = build_safety_wiring("d02", profiles["d02"])

        # Review Focus #3: MCU driving a hardware_cutoff must fail closed
        bad_mcu = copy.deepcopy(base)
        bad_mcu["nets"].append(
            {
                "net_id": "NET-BAD-MCU-STO",
                "from_id": "MCU1",
                "to_id": "KSAFE1",
                "signal_type": "non_safety_cmd",
                "label": "Illegal MCU Override",
            }
        )
        with self.assertRaises(SchemaValidationError):
            validate_safety_wiring(bad_mcu, "d02", profiles["d02"])

        # Review Focus #3: Direct power_source bypass to DOM-ACT actuator must fail closed
        bad_bypass = copy.deepcopy(base)
        bad_bypass["nets"].append(
            {
                "net_id": "NET-BAD-BYPASS",
                "from_id": "PSU1",
                "to_id": "BELT_M",
                "signal_type": "power_supply",
                "label": "Ungated Bypass",
            }
        )
        with self.assertRaises(SchemaValidationError):
            validate_safety_wiring(bad_bypass, "d02", profiles["d02"])

        # Review Focus #3: Removing STO switched_actuator feed to DOM-ACT actuator must fail
        bad_ungated = copy.deepcopy(base)
        bad_ungated["nets"] = [n for n in bad_ungated["nets"] if n["to_id"] != "SCRP_M"]
        with self.assertRaises(SchemaValidationError):
            validate_safety_wiring(bad_ungated, "d02", profiles["d02"])

        # Semantically accurate passive mechanical links on D03, D04, D06
        for mid, expected_from in (("d03", "STOW1"), ("d04", "FAN1"), ("d06", "UVC_H")):
            nl = build_safety_wiring(mid, profiles[mid])
            pass_nets = [n for n in nl["nets"] if n["net_id"].endswith("-PASS")]
            self.assertEqual(len(pass_nets), 1)
            self.assertEqual(pass_nets[0]["from_id"], expected_from)

        # D06 commercial 240 V AC power supply copy must not say Class-II or household mains
        d06_nl = build_safety_wiring("d06", profiles["d06"])
        d06_blob = str(d06_nl)
        self.assertNotIn("Class-II", d06_blob)
        self.assertNotIn("household mains", d06_blob)

        # SVG visual hygiene: no component title overflows its 248px box & labels render cleanly
        for mid in EXPECTED_MACHINE_IDS:
            nl = build_safety_wiring(mid, profiles[mid])
            svg_xml = render_safety_schematic_svg(nl)
            root = ET.fromstring(svg_xml)
            comp_texts = [
                el.text or ""
                for el in root.iter()
                if el.tag.endswith("text") and el.attrib.get("data-role") == "comp-label"
            ]
            self.assertEqual(len(comp_texts), len(nl["components"]))
            for txt in comp_texts:
                self.assertLessEqual(len(txt), 36, f"{mid}: component label too wide: {txt!r}")
            pills = [
                (
                    float(el.attrib["x"]),
                    float(el.attrib["y"]),
                    float(el.attrib["x"]) + float(el.attrib["width"]),
                    float(el.attrib["y"]) + float(el.attrib["height"]),
                )
                for el in root.iter()
                if el.tag.endswith("rect") and el.attrib.get("data-role") == "net-pill"
            ]
            self.assertEqual(len(pills), len(nl["nets"]))
            for i in range(len(pills)):
                for j in range(i + 1, len(pills)):
                    a, b = pills[i], pills[j]
                    overlaps = a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]
                    self.assertFalse(overlaps, f"{mid}: overlapping net label pills {a} vs {b}")


if __name__ == "__main__":
    unittest.main()
