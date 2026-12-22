"""Unit tests for zero-software hardware safety netlists, FMEAs & SVG schematics (D01-D06)."""

from __future__ import annotations

import copy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from dog_machines.ledger import EXPECTED_MACHINE_IDS, validate_all_profiles
from dog_machines.safety_wiring import (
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


if __name__ == "__main__":
    unittest.main()
