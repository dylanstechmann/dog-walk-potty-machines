"""Unit tests for zero-software hardware safety netlists, FMEAs & SVG schematics (D01-D06)."""

from __future__ import annotations

import copy
import itertools
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Callable
from unittest.mock import patch

from dog_machines.ledger import EXPECTED_MACHINE_IDS, validate_all_profiles
from dog_machines.safety_wiring import (
    BRAKE_GRIP_MS,
    RESTART_DWELL_MS,
    SAFETY_WIRING_SCHEMA,
    build_safety_wiring,
    check_parts_listed,
    render_safety_schematic_svg,
    validate_all_safety_wiring,
    validate_safety_wiring,
)
from dog_machines.schemas import SchemaValidationError
from dog_machines.sub_bom import validate_all_sub_boms

REPO_ROOT = Path(__file__).resolve().parents[2]


def _listed_rows(bom: dict[str, Any]) -> list[dict[str, Any]]:
    """Every row of a parts list that can name a part in the wiring diagram."""
    cad_parts = [part for group in bom["groups"].values() for part in group["parts"]]
    return [*bom["electrical_parts"], *bom["cots_fastener_schedule"], *cad_parts]


def _rating(bom: dict[str, Any], part: str) -> dict[str, Any]:
    return next(row["rating"] for row in bom["electrical_parts"] if part in row["ids"])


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

    def test_restart_hold_reset_and_walk_key_are_declared(self) -> None:
        netlists = validate_all_safety_wiring(REPO_ROOT)
        for mid in ("d01", "d02", "d03", "d04", "d06"):
            with self.subTest(machine=mid):
                nl = netlists[mid]
                components = {c["id"]: c for c in nl["components"]}
                rows = {tuple(row["affected_components"]): row for row in nl["single_fault_fmea"]}
                ctp = {row["test_id"]: row for row in nl["ctp_traceability"]}
                ctp01, ctp03 = ctp["CTP-01"]["target_criteria"], ctp["CTP-03"]["target_criteria"]
                for text in (components["KSAFE1"]["spec"], ctp01):
                    self.assertRegex(text, "every command( is)? off")

                # D01-D04 restart after a hold. D06 waits for RST1 instead, so it claims no hold time.
                if mid == "d06":
                    self.assertNotIn("1000 ms", str(nl))
                    self.assertIn("until RST1 is pressed and let go with the tunnel clear", ctp01)
                else:
                    self.assertIn(f"healthy for {RESTART_DWELL_MS} ms", components["KSAFE1"]["spec"])
                    self.assertIn(f">= {RESTART_DWELL_MS} ms", ctp01)
                    self.assertIn(("OCC1", "KCMD1", "KCMD2", "KSAFE1"), rows)

                # Releasing an E-stop restarts nothing.
                estops = [cid for cid, c in components.items() if c["label"].endswith(("E-Stop", "Pull Cords"))]
                self.assertEqual(len(estops), 1)
                for estop in estops:
                    self.assertIn("RST1 is pressed and let go", components["KEST1"]["spec"])
                    self.assertIn("a held or shorted button cannot reset it", components["RST1"]["spec"])
                    self.assertIn("until RST1 is pressed and let go", ctp03)
                    self.assertIn("KEST1 stays open until RST1", rows[estop, "RST1", "KEST1", "KCMD1", "KCMD2"]["hardware_mitigation"])
                self.assertLessEqual({"KEST1", "RST1"}, components.keys())

                # D03's fold switch is a second interlock, so it needs no reset of its own.
                feeds = {(n["from_id"], n["to_id"]) for n in nl["nets"]}
                self.assertEqual({edge for edge in feeds if "STOW1" in edge},
                                 {("STOW1", "KSAFE1"), ("STOW1", "MCU1"), ("STOW1", "STRUT1")} if mid == "d03" else set())

                # Each actuator has its own command, so KCMD1 and KCMD2 can sense all of them independently.
                actuators = {cid for cid, c in components.items() if c["domain"] == "DOM-ACT" and c["safety_role"] == "actuator"}
                self.assertEqual({b for a, b in feeds if a == "MCU1"}, actuators | {"KCMD1", "KCMD2", "LED1"})
                self.assertEqual(len(actuators), 3 if mid in ("d02", "d06") else 2)

                # Only the two walking belts have a walk key and a relay of their own.
                belt = {"d02": "BELT_M", "d06": "CONV_M"}.get(mid)
                self.assertEqual({"WKEY1", "KWALK1"} & components.keys(), {"WKEY1", "KWALK1"} if belt else set())
                if belt:
                    self.assertIn(("WKEY1", "KWALK1", "KCMD1", "KCMD2", belt), rows)
                    self.assertIn("pulling the walk key stops the belt", ctp03)
                # Series KCMD1/KCMD2 single-weld FMEA row must exist on every powered machine (including EDM to MCU1/LED1).
                self.assertIn(("KCMD1", "KCMD2", "KSAFE1", *(("KWALK1",) if belt else ()), "MCU1", "LED1"), rows)

                # Only the wash rules stand between these faults and a load that starts by itself, and the table says so.
                wash = {"MCU1", "LED1", "KEST1", "KSAFE1"}
                software = [row for row in nl["single_fault_fmea"] if row["residual_risk"] == "medium_software_only"]
                self.assertEqual([set(row["affected_components"]) for row in software], {
                    "d01": [wash], "d02": [wash | {"KWALK1"}, {"DIAL1", "WKEY1", "KWALK1", "MCU1", "BELT_M"}],
                    "d03": [wash | {"STOW1"}], "d04": [wash],
                    "d06": [wash | {"KWALK1"}, {"DIAL1", "WKEY1", "KWALK1", "MCU1", "CONV_M"}],
                }[mid])
                self.assertTrue(all(row["hardware_mitigation"].startswith("Software only.") for row in software))

                self.assertNotIn("open_design_gap", {row["residual_risk"] for row in nl["single_fault_fmea"]})
                self.assertEqual(components["KCMD1"]["safety_role"], "logic_non_safety")
                self.assertEqual(components["KCMD2"]["safety_role"], "logic_non_safety")
                expected_led_spec = {
                    "d01": "MCU1 lights it on a stopped blower, status-wire or EDM fault",
                    "d02": "MCU1 lights it on a stopped blower, clogged filter, status-wire or EDM fault",
                    "d03": "MCU1 lights it on a status-wire or EDM fault",
                    "d04": "MCU1 lights it on a status-wire or EDM fault",
                    "d06": "MCU1 lights it on a stopped blower, status-wire or EDM fault",
                }[mid]
                self.assertEqual(components["LED1"]["spec"], expected_led_spec)

    def test_sensors_and_brake_are_wired_where_the_fault_table_needs_them(self) -> None:
        netlists = validate_all_safety_wiring(REPO_ROOT)
        reports = {
            mid: {(n["from_id"], n["to_id"]) for n in nl["nets"] if n["signal_type"] == "status_signal"} for mid, nl in netlists.items()
        }
        heater, blower, lamp = ("TEMP1", "MCU1"), ("FAN1", "MCU1"), ("MCU1", "LED1")
        relays = {("KEST1", "MCU1"), ("KSAFE1", "MCU1")}
        edm = {("KCMD1", "MCU1"), ("KCMD2", "MCU1")}
        self.assertEqual(reports, {
            "d01": {heater, blower, lamp, *relays, *edm},
            "d02": {heater, blower, lamp, *relays, *edm, ("DP1", "MCU1"), ("DIAL1", "MCU1"), ("KWALK1", "MCU1")},
            "d03": {heater, lamp, *relays, *edm, ("STOW1", "MCU1")},
            "d04": {heater, lamp, *relays, *edm},
            "d05": set(),
            "d06": {heater, blower, lamp, *relays, *edm, ("DIAL1", "MCU1"), ("KWALK1", "MCU1")},
        })
        # Both D02 and D06 belt brakes have their own contact on both relays, and their power also runs through the motor's output.
        for mid, motor, fmea_count in (("d02", "BELT_M", 14), ("d06", "CONV_M", 13)):
            with self.subTest(machine=mid):
                into_brake = {(n["from_id"], n["signal_type"]) for n in netlists[mid]["nets"] if n["to_id"] == "SPR_BRK"}
                self.assertEqual(into_brake, {
                    ("KSAFE1", "switched_actuator"), ("KWALK1", "switched_actuator"),
                    (motor, "non_safety_cmd"), (motor, "mechanical_link"),
                })
                faults = {row["scenario"]: row for row in netlists[mid]["single_fault_fmea"]}
                self.assertEqual(len(faults), fmea_count)
                charge = next(row for scenario, row in faults.items() if scenario.startswith("Charge stored in the belt motor"))
                self.assertIn(f"grips about {BRAKE_GRIP_MS} ms after its contact opens", charge["hardware_mitigation"])
                stuck = next(row for scenario, row in faults.items() if "brake output sticks on" in scenario)
                self.assertIn("With the key in, the stopped belt can roll", stuck["hardware_mitigation"])

    def test_fault_table_may_only_count_on_drawn_parts(self) -> None:
        profile = validate_all_profiles(REPO_ROOT)["d02"]
        base = build_safety_wiring("d02", profile)
        for text, message in (
            ("TEMP2 opens the heater.", "counts on ['TEMP2'], which no diagram has"),
            ("DUMP_V drains the tank and LED2 lights.", "counts on ['DUMP_V', 'LED2'], which no diagram has"),
            ("The thermistor reads high.", "must name the 'thermistor' part by its ID"),
            ("Tachometer loss stops the wash.", "must name the 'Tach' part by its ID"),
            ("An owner LED lights.", "must name the 'LED' part by its ID"),
            ("A sensor stops the wash.", "must name the 'sensor' part by its ID"),
            ("Differential pressure stops the wash.", "must name the 'Differential pressure' part by its ID"),
        ):
            for field in ("scenario", "hardware_mitigation"):
                bad = copy.deepcopy(base)
                bad["single_fault_fmea"][4][field] = text
                with self.subTest(text=text, field=field):
                    with self.assertRaisesRegex(SchemaValidationError, re.escape(f"FMEA 'FMEA-D02-05' {message}")):
                        validate_safety_wiring(bad, "d02", profile)

    def test_each_relay_rule_rejects_the_wiring_it_forbids(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)

        def assert_rejected(mid: str, message: str, *, drop: tuple = (), add: tuple = (), parts: tuple = ()) -> None:
            """Remove or add nets, written as (from, to, signal), then expect that message."""
            nl = build_safety_wiring(mid, profiles[mid])
            nets = [n for n in nl["nets"] if (n["from_id"], n["to_id"], n["signal_type"]) not in drop]
            self.assertEqual(len(nl["nets"]) - len(nets), len(drop))
            nl["nets"] = nets + [
                {"net_id": f"NET-{mid.upper()}-BAD_{i}", "from_id": a, "to_id": b, "signal_type": signal, "label": "Bad"}
                for i, (a, b, signal) in enumerate(add)
            ]
            nl["components"] = [c for c in nl["components"] if c["id"] not in parts]
            with self.subTest(machine=mid, message=message, drop=drop, add=add):
                with self.assertRaisesRegex(SchemaValidationError, re.escape(message)):
                    validate_safety_wiring(nl, mid, profiles[mid])

        sto, power, inhibit, reset = "safety_sto", "power_supply", "start_inhibit", "manual_reset"
        command, switched, status = "non_safety_cmd", "switched_actuator", "status_signal"

        # The Wave 22 circuit: PAW1 in the KSAFE1 loop, so releasing the E-stop could restart a load.
        assert_rejected(
            "d01", "an E-stop needs KEST1", parts=("KEST1", "RST1"),
            drop=(("PSU1", "KEST1", power), ("PAW1", "KEST1", sto), ("RST1", "KEST1", reset), ("KEST1", "KSAFE1", sto), ("KEST1", "MCU1", status)),
            add=(("PSU1", "KSAFE1", power), ("PAW1", "KSAFE1", sto)),
        )
        d02_reports = ["DIAL1", "DP1", "KCMD1", "KCMD2", "KEST1", "KSAFE1", "KWALK1", "LED1", "TEMP1"]
        d02_rules = (
            ("PSU1 may feed only KEST1 and FAN1", (), (("PSU1", "KSAFE1", power),)),
            ("PSU1 may feed only KEST1 and FAN1", (), (("PSU1", "KWALK1", power),)),
            ("OCC1 must open KSAFE1", (("OCC1", "KSAFE1", sto),), ()),
            ("KEST1 must be opened by ['PAW1'] alone", (("PAW1", "KEST1", sto),), ()),
            ("KEST1 must be opened by ['PAW1'] alone", (), (("OCC1", "KEST1", sto),)),
            ("RST1 must connect exclusively to ['KEST1'] via manual_reset", (("RST1", "KEST1", reset),), ()),
            ("KEST1 must be reset by RST1 alone", (), (("WKEY1", "KEST1", reset),)),
            ("KEST1 non-status outputs must feed ['KSAFE1', 'KWALK1'] via safety_sto alone", (("KEST1", "KSAFE1", sto),), ()),
            ("KEST1 non-status outputs must feed ['KSAFE1', 'KWALK1'] via safety_sto alone", (("KEST1", "KWALK1", sto),), ()),
            ("KCMD1 must block the start of ['KSAFE1', 'KWALK1'] alone", (("KCMD1", "KSAFE1", inhibit),), ()),
            ("KCMD1 must block the start of ['KSAFE1', 'KWALK1'] alone", (("KCMD1", "KWALK1", inhibit),), ()),
            ("illegally links non-safety logic to hardware_cutoff", (), (("KCMD1", "KEST1", inhibit),)),
            ("KCMD2 must block the start of ['KSAFE1', 'KWALK1'] alone", (("KCMD2", "KSAFE1", inhibit),), ()),
            ("KCMD2 must block the start of ['KSAFE1', 'KWALK1'] alone", (("KCMD2", "KWALK1", inhibit),), ()),
            ("illegally links non-safety logic to hardware_cutoff", (), (("KCMD2", "KEST1", inhibit),)),
            ("KCMD1 must sense the MCU1 commands", (("MCU1", "KCMD1", command),), ()),
            ("KCMD2 must sense the MCU1 commands", (("MCU1", "KCMD2", command),), ()),
            ("MCU1 must drive every actuator, KCMD1 and KCMD2, and nothing else", (("MCU1", "SCRP_M", command),), ()),
            ("MCU1 must drive every actuator, KCMD1 and KCMD2, and nothing else", (("MCU1", "WASH_V", command),), ()),
            ("illegally links non-safety logic to hardware_cutoff", (), (("MCU1", "FAN1", command),)),
            ("BELT_M power feeds must be [('KSAFE1', 'switched_actuator'), ('KWALK1', 'switched_actuator'), ('MCU1', 'non_safety_cmd')] alone", (("KWALK1", "BELT_M", switched),), ()),
            ("SCRP_M power feeds must be [('KSAFE1', 'switched_actuator'), ('MCU1', 'non_safety_cmd')] alone", (), (("KWALK1", "SCRP_M", switched),)),
            # The brake on the motor's supply alone, as it was before Wave 26, or on one relay of the two.
            ("KSAFE1 non-status outputs must be",
             (("KSAFE1", "SPR_BRK", switched), ("KWALK1", "SPR_BRK", switched)), ()),
            ("KSAFE1 non-status outputs must be", (("KSAFE1", "SPR_BRK", switched),), ()),
            ("SPR_BRK needs its own contact on each of ['KSAFE1', 'KWALK1']", (("KWALK1", "SPR_BRK", switched),), ()),
            # A sensor that is cut off, drives something, or has its report replaced by a command.
            *((f"{d02_reports} must each be wired to MCU1 for status alone", ((part, "MCU1", status),), ())
              for part in ("TEMP1", "DP1", "DIAL1", "KEST1", "KSAFE1", "KWALK1", "KCMD1", "KCMD2")),
            (f"{d02_reports} must each be wired to MCU1 for status alone", (("MCU1", "LED1", status),), ()),
            ("illegally links non-safety logic to hardware_cutoff", (), (("TEMP1", "SCRP_M", status),)),
            ("illegally links non-safety logic to hardware_cutoff", (), (("DP1", "SCRP_M", command),)),
            ("illegally links non-safety logic to hardware_cutoff", (), (("DIAL1", "BELT_M", command),)),
            ("LED1 shows a stopped blower, so FAN1 must report its speed", (("FAN1", "MCU1", status),), ()),
            ("KWALK1 incoming nets must be [('KCMD1', 'start_inhibit'), ('KCMD2', 'start_inhibit'), ('KEST1', 'safety_sto'), ('WKEY1', 'safety_sto')] alone", (("WKEY1", "KWALK1", sto),), ()),
            ("KWALK1 incoming nets must be [('KCMD1', 'start_inhibit'), ('KCMD2', 'start_inhibit'), ('KEST1', 'safety_sto'), ('WKEY1', 'safety_sto')] alone", (), (("OCC1", "KWALK1", sto),)),
            ("KSAFE1 incoming nets must be [('KCMD1', 'start_inhibit'), ('KCMD2', 'start_inhibit'), ('KEST1', 'safety_sto'), ('OCC1', 'safety_sto'), ('WKEY1', 'safety_sto')] alone", (("WKEY1", "KSAFE1", sto),), ()),
            # Logic may keep a relay from closing. It may do nothing else to one.
            ("illegally links non-safety logic to hardware_cutoff", (), (("KCMD1", "KSAFE1", sto),)),
            ("illegally links non-safety logic to hardware_cutoff", (), (("KCMD2", "KSAFE1", sto),)),
            ("illegally links non-safety logic to hardware_cutoff", (), (("KCMD1", "KEST1", reset),)),
            ("illegally links non-safety logic to hardware_cutoff", (), (("MCU1", "KWALK1", inhibit),)),
            ("only KCMD1 and KCMD2 may carry start_inhibit", (), (("OCC1", "KSAFE1", inhibit),)),
        )
        for message, drop, add in d02_rules:
            assert_rejected("d02", message, drop=drop, add=add)
        # Dropping KCMD2 altogether must be rejected too.
        assert_rejected(
            "d02", "both KCMD1 and KCMD2 are required in series for single-fault command sensing",
            parts=("KCMD2",),
            drop=(("MCU1", "KCMD2", command), ("KCMD2", "KSAFE1", inhibit), ("KCMD2", "KWALK1", inhibit), ("KCMD2", "MCU1", status)),
        )
        # Without a dial nothing sets the walking speed. Without the light nobody knows why the washes stopped.
        assert_rejected("d02", "a walking belt needs DIAL1 to set its speed", parts=("DIAL1",), drop=(("DIAL1", "MCU1", status),))
        assert_rejected("d02", "MCU1 holds back washes when DP1 shows a clogged filter, so LED1 must say so",
                        parts=("LED1",), drop=(("MCU1", "LED1", status),))
        # D06 shares the rules (including SPR_BRK, DIAL1, FAN1 tach, and paired relay status) calling its belt CONV_M and E-stop PULL1.
        d06_reports = ["DIAL1", "KCMD1", "KCMD2", "KEST1", "KSAFE1", "KWALK1", "LED1", "TEMP1"]
        assert_rejected("d06", "KEST1 must be opened by ['PULL1'] alone", drop=(("PULL1", "KEST1", sto),))
        assert_rejected("d06", "CONV_M power feeds must be [('KSAFE1', 'switched_actuator'), ('KWALK1', 'switched_actuator'), ('MCU1', 'non_safety_cmd')] alone", drop=(("KWALK1", "CONV_M", switched),))
        assert_rejected("d06", "KSAFE1 non-status outputs must be",
                        drop=(("KSAFE1", "SPR_BRK", switched), ("KWALK1", "SPR_BRK", switched)))
        assert_rejected("d06", "KSAFE1 non-status outputs must be", drop=(("KSAFE1", "SPR_BRK", switched),))
        assert_rejected("d06", "KSAFE1 non-status outputs must be", add=(("KSAFE1", "UV_SH", switched),))
        assert_rejected("d06", "a walking belt needs DIAL1 to set its speed", parts=("DIAL1",), drop=(("DIAL1", "MCU1", status),))
        assert_rejected("d06", "LED1 shows a stopped blower, so FAN1 must report its speed", drop=(("FAN1", "MCU1", status),))
        for part in ("KCMD1", "KCMD2", "KEST1", "KSAFE1", "KWALK1", "DIAL1"):
            assert_rejected("d06", f"{d06_reports} must each be wired to MCU1 for status alone", drop=((part, "MCU1", status),))
        for mid in ("d01", "d02", "d03", "d04", "d06"):
            assert_rejected(mid, "MCU1 needs TEMP1 to know how hot the rinse heater is",
                            parts=("TEMP1",), drop=(("TEMP1", "MCU1", status),))
        assert_rejected("d01", "LED1 shows a stopped blower, so FAN1 must report its speed", drop=(("FAN1", "MCU1", status),))
        assert_rejected("d01", "['KCMD1', 'KCMD2', 'KEST1', 'KSAFE1', 'LED1', 'TEMP1'] must each be wired to MCU1 for status alone", drop=(("MCU1", "LED1", status),))
        assert_rejected("d04", "['KCMD1', 'KCMD2', 'KEST1', 'KSAFE1', 'LED1', 'TEMP1'] must each be wired to MCU1 for status alone", drop=(("KSAFE1", "MCU1", status),))
        assert_rejected("d04", "['KCMD1', 'KCMD2', 'KEST1', 'KSAFE1', 'LED1', 'TEMP1'] must each be wired to MCU1 for status alone", drop=(("MCU1", "LED1", status),))
        for mid in ("d03", "d04", "d06"):
            assert_rejected(mid, "MCU1 latches a KCMD EDM or status-wire fault, so LED1 must say so",
                            parts=("LED1",), drop=(("MCU1", "LED1", status),))
        assert_rejected("d06", "MCU1 must drive every actuator, KCMD1 and KCMD2", drop=(("MCU1", "MAC_P", command),))
        assert_rejected("d06", "KCMD2 must block the start of ['KSAFE1', 'KWALK1'] alone", drop=(("KCMD2", "KWALK1", inhibit),))
        assert_rejected("d06", "RST1 must connect exclusively to ['KEST1', 'KSAFE1'] via manual_reset", drop=(("RST1", "KSAFE1", reset),))
        assert_rejected("d02", "RST1 must connect exclusively to ['KEST1'] via manual_reset", add=(("RST1", "KSAFE1", reset),))
        assert_rejected("d02", "RST1 must connect exclusively to ['KEST1'] via manual_reset", add=(("RST1", "KSAFE1", sto),))
        assert_rejected("d06", "UVC_H power feeds must be [('MCU1', 'non_safety_cmd'), ('TFUSE1', 'switched_actuator')] alone", add=(("KSAFE1", "UVC_H", switched),))
        assert_rejected("d06", "only PSU1 may emit power_supply nets", add=(("KSAFE1", "UVC_H", power),))
        assert_rejected("d06", "UVC_H power feeds must be [('MCU1', 'non_safety_cmd'), ('TFUSE1', 'switched_actuator')] alone", add=(("KSAFE1", "UVC_H", command),))
        assert_rejected("d02", "WASH_V power feeds must be [('MCU1', 'non_safety_cmd'), ('TFUSE1', 'switched_actuator')] alone", add=(("KSAFE1", "WASH_V", switched),))
        assert_rejected("d06", "TFUSE1 must be fed exclusively by KSAFE1 via safety_sto", drop=(("KSAFE1", "TFUSE1", sto),))
        assert_rejected("d06", "only PSU1 may emit power_supply nets", add=(("KSAFE1", "TFUSE1", power),))
        assert_rejected("d06", "only PSU1 may emit power_supply nets", add=(("KEST1", "TFUSE1", power),))
        assert_rejected("d06", "TFUSE1 must feed exactly one DOM-ACT thermal actuator", add=(("TFUSE1", "MAC_P", sto),))
        assert_rejected("d06", "KEST1 non-status outputs must feed ['KSAFE1', 'KWALK1'] via safety_sto alone",
                        drop=(("KSAFE1", "MAC_P", switched),), add=(("KEST1", "MAC_P", switched),))
        assert_rejected("d06", "invalid signal_type", add=(("KSAFE1", "UVC_H", "bogus_signal"),))
        # Extra power_source or non-isolated DOM-LOGIC component driving hardware_cutoff must fail closed.
        d06_base = build_safety_wiring("d06", profiles["d06"])
        d06_nl = copy.deepcopy(d06_base)
        d06_nl["components"].append({
            "id": "PSU2", "label": "Rogue PSU", "domain": "DOM-SUPPLY",
            "safety_role": "power_source", "hardware_status": "unmeasured",
        })
        with self.assertRaisesRegex(SchemaValidationError, "sole power_source"):
            validate_safety_wiring(d06_nl, "d06", profiles["d06"])
        d06_noniso = copy.deepcopy(d06_base)
        d06_noniso["components"].append({
            "id": "DBG1", "label": "Debug Tap", "domain": "DOM-LOGIC",
            "safety_role": "passive_mechanical", "hardware_status": "unmeasured",
        })
        d06_noniso["nets"].append({
            "net_id": "NET-D06-BAD_ISO", "from_id": "DBG1", "to_id": "KSAFE1",
            "signal_type": sto, "label": "Bad",
        })
        with self.assertRaisesRegex(SchemaValidationError, "illegally links non-safety logic to hardware_cutoff"):
            validate_safety_wiring(d06_noniso, "d06", profiles["d06"])
        # Moving KWALK1 into non-isolated DOM-LOGIC, KCMD1->RST1 cross-domain, or FAN1->KSAFE1 power_supply must fail closed.
        d06_kwalk_logic = copy.deepcopy(d06_base)
        for c in d06_kwalk_logic["components"]:
            if c["id"] == "KWALK1":
                c["domain"], c["safety_role"] = "DOM-LOGIC", "logic_non_safety"
        with self.assertRaisesRegex(SchemaValidationError, "illegally links non-safety logic|safety_role='hardware_cutoff'"):
            validate_safety_wiring(d06_kwalk_logic, "d06", profiles["d06"])
        assert_rejected("d06", "illegally links non-safety logic to hardware_cutoff", add=(("KCMD1", "RST1", command),))
        assert_rejected("d06", "only PSU1 may emit power_supply nets", add=(("FAN1", "KSAFE1", power),))

        # D03 as it was before Wave 24, with a fold switch and no E-stop.
        assert_rejected(
            "d03", "a powered machine needs both", parts=("PAW1", "KEST1", "RST1"),
            drop=(("PSU1", "KEST1", power), ("PAW1", "KEST1", sto), ("RST1", "KEST1", reset), ("KEST1", "KSAFE1", sto), ("KEST1", "MCU1", status)),
            add=(("PSU1", "KSAFE1", power),),
        )
        # Its fold switch must open KSAFE1. In the KEST1 loop it would ask for a reset after every fold.
        assert_rejected("d03", "STOW1 must open KSAFE1", drop=(("STOW1", "KSAFE1", sto),))
        assert_rejected("d03", "KEST1 must be opened by ['PAW1'] alone", add=(("STOW1", "KEST1", sto),))
        assert_rejected("d03", "KEST1 must be opened by ['PAW1'] alone", drop=(("PAW1", "KEST1", sto),))
        assert_rejected("d03", "RST1 must connect exclusively to ['KEST1'] via manual_reset", drop=(("RST1", "KEST1", reset),))
        assert_rejected("d03", "PSU1 may feed only KEST1 and FAN1", add=(("PSU1", "KSAFE1", power),))
        assert_rejected("d03", "OCC1 must open KSAFE1", drop=(("OCC1", "KSAFE1", sto),))
        assert_rejected("d03", "KCMD1 must block the start of ['KSAFE1'] alone", drop=(("KCMD1", "KSAFE1", inhibit),))
        assert_rejected("d03", "KCMD2 must block the start of ['KSAFE1'] alone", drop=(("KCMD2", "KSAFE1", inhibit),))
        assert_rejected("d03", "MCU1 must drive every actuator, KCMD1 and KCMD2", drop=(("MCU1", "MIST_V", command),))
        # Without this, lowering the deck could start a wash.
        assert_rejected("d03", "['KCMD1', 'KCMD2', 'KEST1', 'KSAFE1', 'LED1', 'STOW1', 'TEMP1'] must each be wired to MCU1 for status alone", drop=(("STOW1", "MCU1", status),))

    def test_parts_lists_match_the_diagrams(self) -> None:
        netlists = validate_all_safety_wiring(REPO_ROOT)
        boms = validate_all_sub_boms(REPO_ROOT)

        def assert_rejected(machine_id: str, message: str, change: Callable[[dict[str, Any]], Any]) -> None:
            bad = copy.deepcopy(boms[machine_id])
            change(bad)
            with self.subTest(machine=machine_id, message=message):
                with self.assertRaisesRegex(SchemaValidationError, re.escape(message)):
                    check_parts_listed(netlists[machine_id], bad)

        for mid, netlist in netlists.items():
            for part in (component["id"] for component in netlist["components"]):

                def drop(bom: dict[str, Any]) -> None:
                    for row in _listed_rows(bom):
                        row["ids"] = [name for name in row.get("ids", []) if name != part]

                assert_rejected(mid, f"does not list ['{part}']", drop)

        for mid, message, change in (
            ("d03", "lists parts no diagram has, ['KWALK1']", lambda bom: bom["electrical_parts"][0]["ids"].append("KWALK1")),
            ("d05", "lists parts no diagram has, ['PSU1']", lambda bom: bom["cots_fastener_schedule"][0].update(ids=["PSU1"])),
            ("d04", "lists as both electrical and mechanical ['GATE_M']",
             lambda bom: bom["cots_fastener_schedule"][0].update(ids=["GATE_M"])),
            ("d01", "KSAFE1 needs start_delay_ms 1000, not 500", lambda bom: _rating(bom, "KSAFE1").update(start_delay_ms=500)),
            ("d02", "KSAFE1 needs start_delay_ms 1000, not None", lambda bom: _rating(bom, "KSAFE1").pop("start_delay_ms")),
            ("d06", "KSAFE1 needs start_delay_ms None, not 1000", lambda bom: _rating(bom, "KSAFE1").update(start_delay_ms=1000)),
            ("d03", "TFUSE1 needs trip_c 40, not 45", lambda bom: _rating(bom, "TFUSE1").update(trip_c=45)),
            ("d06", "TFUSE1 needs trip_c 40, not None", lambda bom: _rating(bom, "TFUSE1").pop("trip_c")),
            ("d02", "SPR_BRK needs grip_ms 31, not 57", lambda bom: _rating(bom, "SPR_BRK").update(grip_ms=57)),
            ("d02", "SPR_BRK needs grip_ms 31, not None", lambda bom: _rating(bom, "SPR_BRK").pop("grip_ms")),
            ("d06", "SPR_BRK needs grip_ms 31, not 57", lambda bom: _rating(bom, "SPR_BRK").update(grip_ms=57)),
            ("d06", "SPR_BRK needs grip_ms 31, not None", lambda bom: _rating(bom, "SPR_BRK").pop("grip_ms")),
        ):
            assert_rejected(mid, message, change)

        # The command-line check has to run it too.
        short = copy.deepcopy(boms)
        short["d03"]["electrical_parts"] = [row for row in short["d03"]["electrical_parts"] if row["ids"] != ["KEST1"]]
        with patch("dog_machines.safety_wiring.validate_all_sub_boms", return_value=short):
            with self.assertRaisesRegex(SchemaValidationError, re.escape("d03/sub-bom.json does not list ['KEST1']")):
                validate_all_safety_wiring(REPO_ROOT)

    def test_enforces_mcu_isolation_ungated_actuator_and_passive_links(self) -> None:
        profiles = validate_all_profiles(REPO_ROOT)
        base = build_safety_wiring("d02", profiles["d02"])

        # Review Focus #3: MCU driving a hardware_cutoff must fail closed
        bad_mcu = copy.deepcopy(base)
        bad_mcu["nets"].append(
            {
                "net_id": "NET-D02-BAD_MCU_STO",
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
                "net_id": "NET-D02-BAD_BYPASS",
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

        # D06 commercial 240 V AC power supply copy must not say Class-II or household mains,
        # and FMEA-D06-03 / CTP-03 must include SPR_BRK alongside UV_SH.
        d06_nl = build_safety_wiring("d06", profiles["d06"])
        d06_blob = str(d06_nl)
        self.assertNotIn("Class-II", d06_blob)
        self.assertNotIn("household mains", d06_blob)
        fmea03 = next(r for r in d06_nl["single_fault_fmea"] if r["fault_id"] == "FMEA-D06-03")
        self.assertIn("SPR_BRK", fmea03["affected_components"])
        ctp03 = next(r for r in d06_nl["ctp_traceability"] if r["test_id"] == "CTP-03")
        self.assertIn("SPR_BRK", ctp03["verified_components"])

        # Invalid net_id format (including quotes/markup injection) must fail closed.
        bad_net_id = copy.deepcopy(d06_nl)
        bad_net_id["nets"][0]["net_id"] = 'NET-D06-BAD" onload="x'
        with self.assertRaisesRegex(SchemaValidationError, "invalid net_id format"):
            validate_safety_wiring(bad_net_id, "d06", profiles["d06"])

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
            by_net = {
                el.attrib["data-net"]: (
                    float(el.attrib["x"]),
                    float(el.attrib["y"]),
                    float(el.attrib["x"]) + float(el.attrib["width"]),
                    float(el.attrib["y"]) + float(el.attrib["height"]),
                )
                for el in root.iter()
                if el.tag.endswith("rect") and el.attrib.get("data-role") == "net-pill"
            }
            pills = list(by_net.values())
            self.assertEqual(len(pills), len(nl["nets"]))
            comp_boxes = []
            for el in root.iter():
                if el.attrib.get("data-role") == "comp-box":
                    x, y, w, h = (float(el.attrib[k]) for k in ("x", "y", "width", "height"))
                    comp_boxes.append((x, y, x + w, y + h))
            self.assertEqual(len(comp_boxes), len(nl["components"]))
            for a, b in itertools.combinations(comp_boxes, 2):
                self.assertFalse(a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1], f"{mid}: boxes {a} and {b} overlap")
            # Each label is centered on its own line, or just above it between two boxes. No line runs behind a box.
            for el in root.iter():
                if el.tag.endswith("path") and "data-net" in el.attrib:
                    numbers = [float(n) for n in re.findall(r"[\d.]+", el.attrib["d"])]
                    points = list(zip(numbers[::2], numbers[1::2]))
                    x0, y0, x1, y1 = by_net[el.attrib["data-net"]]
                    x, y = (x0 + x1) / 2, (y0 + y1) / 2
                    on_line = any(
                        ay == by and min(ax, bx) - 0.1 <= x <= max(ax, bx) + 0.1 and -0.1 <= ay - y <= 15
                        for (ax, ay), (bx, by) in zip(points, points[1:])
                    )
                    self.assertTrue(on_line, f"{mid}: the {el.attrib['data-net']} label is off its line")
                    behind = any(
                        max(ax, bx) > x0 and min(ax, bx) < x1 and max(ay, by) > y0 and min(ay, by) < y1
                        for (ax, ay), (bx, by) in zip(points, points[1:]) for x0, y0, x1, y1 in comp_boxes
                    )
                    self.assertFalse(behind, f"{mid}: {el.attrib['data-net']} runs behind a box")
            for i in range(len(pills)):
                for j in range(i + 1, len(pills)):
                    a, b = pills[i], pills[j]
                    overlaps = a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]
                    self.assertFalse(overlaps, f"{mid}: overlapping net label pills {a} vs {b}")
            for net_id, pill in by_net.items():
                for box in comp_boxes:
                    overlaps = pill[0] < box[2] and pill[2] > box[0] and pill[1] < box[3] and pill[3] > box[1]
                    self.assertFalse(overlaps, f"{mid}: net pill {net_id} {pill} overlaps component box {box}")


if __name__ == "__main__":
    unittest.main()
