"""Zero-dependency hardware safety netlists, single-fault FMEAs, and vector SVG schematics (D01-D06).

Generates and validates:
- ``machines/d01..d06/safety-wiring.json``
- ``docs/schematics/d01..d06_safety_schematic.svg``
- ``docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md``

All physical protective functions, trip latencies, and bench test criteria
remain strictly ``unmeasured`` on real hardware (``simulation_only: true``).
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dog_machines import deck_switches
from dog_machines.ledger import (
    EXPECTED_MACHINE_IDS,
    loads_strict_json,
    repo_root_from_module,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    validate_status_boundary,
)
from dog_machines.sub_bom import validate_all_sub_boms
from dog_machines.wash_controller import CLEAR_MS, RULES, SKEW_MS, VISIT_MS

SAFETY_WIRING_SCHEMA = "dog-walk-potty-machines/safety-wiring-netlist/1"

# Targets shared by the powered netlists and the commercial tunnel simulation.
STO_DROP_LIMIT_MS = 25
THERMAL_CUTOFF_LIMIT_C = 40
OCCUPANCY_TEST_KG = 5
# How long every KSAFE1 input must stay healthy before D01-D04 re-energize. A dog that hops
# 0.30 m leaves the pad for 2 * sqrt(2h / g) = 0.49 s, so 1 s allows twice that. Assumed, not measured.
RESTART_DWELL_MS = 1000
# How long D02's belt brake takes to grip once a relay contact cuts its supply. An 8 N·m Kendrion INTORQ BFK458
# with a 205 V coil averages 31 ms, provided the contact is on its DC side and a varistor, not a plain diode, protects
# the coil. D02's coil is 24 V.
BRAKE_GRIP_MS = 31
# Motors that carry a dog. OCC1 opens KSAFE1 whenever a dog is on the deck, so these need KWALK1 as well.
WALK_BELTS = {"BELT_M", "CONV_M"}
# Parts a wire harness needs that no wiring diagram draws: the mains cord, fuses and terminals.
HARNESS_ONLY_PART = re.compile(r"AC_GFCI|F\d+|TB\d")

# Parts that only report something to MCU1 or the owner. They can neither move a load nor reach a safety relay.
STATUS_PARTS: dict[str, tuple[str, str]] = {
    "TEMP1": ("Heater Thermistor", "Tells MCU1 how hot the rinse heater is, so it can switch the heater off at 36 C. TFUSE1 works without it"),
    "DP1": ("Filter Pressure Switch", "Tells MCU1 when the carbon filter is clogged. Its trip pressure has to be set on the bench"),
    "DIAL1": ("Walk Speed Dial", "Sets the walking speed. MCU1 starts the belt only after the dial has been at zero with the walk key in"),
    "LED1": ("Fault Light", "MCU1 lights it on a status-wire or EDM fault"),
}
# The net each one uses. A blower with a speed output reports too, and so do the relays and D03's fold switch.
STATUS_NETS: dict[str, tuple[str, str]] = {
    "TEMP1": ("TEMP", "Heater Temperature"),
    "FAN1": ("TACH", "Fan Speed"),
    "DP1": ("CLOG", "Filter Clogged"),
    "DIAL1": ("DIAL", "Walk Speed"),
    "LED1": ("FAULT", "Fault Light On"),
    "KEST1": ("KEST", "E-Stop Reset (NO/NC)"),
    "KSAFE1": ("KSAFE", "Loads Powered (NO/NC)"),
    "KWALK1": ("KWALK", "Belt Powered (NO/NC)"),
    "STOW1": ("DECK", "Deck Down (NC/NO)"),
    "KCMD1": ("EDM1", "KCMD1 EDM (NO)"),
    "KCMD2": ("EDM2", "KCMD2 EDM (NO)"),
}
# How the fault table names a part, and words that mean one was left unnamed. An unnamed part can be missing unnoticed.
PART_ID = re.compile(r"\b(?:[A-Z]{2,}\d|[A-Z]{3,}_[A-Z]+)\b")
UNNAMED_PART = re.compile(r"thermistor|\btach|\bLED\b|\bsensor|pressure switch|differential pressure", re.IGNORECASE)
NET_ID_RE = re.compile(r"^NET-D0[1-6]-[A-Z0-9_]+$")

VALID_SAFETY_ROLES: tuple[str, ...] = (
    "power_source",
    "hardware_cutoff",
    "manual_reset",
    "passive_mechanical",
    "actuator",
    "logic_non_safety",
    "test_point",
)

ROLE_COLORS: dict[str, tuple[str, str]] = {
    "power_source": ("#422a0d", "#f59e0b"),
    "hardware_cutoff": ("#451219", "#ef4444"),
    "manual_reset": ("#2d1f47", "#c084fc"),
    "passive_mechanical": ("#0f3526", "#22c55e"),
    "actuator": ("#132a44", "#38bdf8"),
    "logic_non_safety": ("#242933", "#94a3b8"),
    "test_point": ("#2d1f47", "#c084fc"),
}

# Lightened role-caption colors where the border color falls below WCAG AA on the dark box fill.
ROLE_TEXT_COLORS: dict[str, str] = {
    "hardware_cutoff": "#fca5a5",
}


def _powered_blueprint(
    mid: str,
    profile: dict[str, Any],
    *,
    arch_class: str,
    supply_spec: str,
    occupancy_spec: str,
    extra_interlock: tuple[str, str, str],
    actuators: list[tuple[str, str, str]],
    odor_blower_spec: str,
    passive_element: tuple[str, str, str],
    passive_link_from: str,
    passive_link_label: str,
    fmea_extra: dict[str, str],
    fold_switch: tuple[str, str, str] | None = None,
    reports: tuple[str, ...] = (),
    belt_brake: bool = False,
    belt_brake_element: tuple[str, str, str] | None = None,
) -> dict[str, Any]:
    """`reports` lists what tells MCU1 or the owner something, besides TEMP1. `belt_brake` needs power to release."""
    code = profile["code"]
    is_commercial = "commercial" in str(profile["mechanics"]["power_class"]).lower()
    guard_id, guard_label, guard_spec = extra_interlock
    belt_id = actuators[0][0] if actuators[0][0] in WALK_BELTS else None
    has_brake = belt_brake or belt_brake_element is not None
    brake_id = belt_brake_element[0] if belt_brake_element is not None else passive_element[0]
    load_relays = "KSAFE1 and KWALK1" if belt_id else "KSAFE1"
    walk_loads = f"{belt_id} and its brake" if has_brake else belt_id
    # The wash rules need to know what each relay is doing; every powered machine monitors KCMD1/KCMD2 EDM and lights LED1.
    switches = ("KEST1", "KSAFE1", *(("KWALK1",) if belt_id else ()), *(("STOW1",) if fold_switch else ())) if mid in RULES else ()
    reports = ("TEMP1", *reports, *(("LED1",) if "LED1" not in reports else ()), *switches, "KCMD1", "KCMD2")
    # D01-D04 restart by themselves after a hold. D06 needs a second press of RST1.
    if is_commercial:
        sto_targets = f"<= {STO_DROP_LIMIT_MS} ms target, unmeasured"
        relay_restart = "; re-closes only when RST1 is pressed and let go with the tunnel clear and every command off"
        ctp01_restart = ", and stays at 0 V until RST1 is pressed and let go with the tunnel clear and every command off"
    else:
        sto_targets = f"<= {STO_DROP_LIMIT_MS} ms drop and >= {RESTART_DWELL_MS} ms restart dwell targets, unmeasured"
        relay_restart = f"; start delay holds it open until every input has stayed healthy for {RESTART_DWELL_MS} ms and every command is off"
        ctp01_restart = (
            f", and stays at 0 V until every command is off and the deck has been clear for >= {RESTART_DWELL_MS} ms; "
            f"the loads that just open each deck switch add up to <= {deck_switches.TRIP_SUM_LIMIT_KG:g} kg"
        )
    supply_domain_name = (
        "Commercial 240 V AC GFCI & Isolated Safety PSU"
        if is_commercial
        else "Isolated Mains & IEC Class II SELV Power Input"
    )
    psu_label = "240V Commercial GFCI PSU" if is_commercial else "GFCI + IEC Class II PSU"
    mains_loss_scenario = (
        "Sudden 240 V commercial mains power loss mid-cycle"
        if is_commercial
        else "Sudden household mains power loss mid-cycle"
    )
    domains = [
        {
            "domain_id": "DOM-SUPPLY",
            "name": supply_domain_name,
            "nominal_rating": supply_spec,
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-ESTOP",
            "name": "E-Stop Relay With Manual Reset",
            "nominal_rating": f"Dual-channel NC E-stop -> KEST1 (<= {STO_DROP_LIMIT_MS} ms drop target, unmeasured); re-closes only when RST1 is pressed and let go",
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-STO",
            "name": "Zero-Software Hardware STO Safety Chain",
            "nominal_rating": f"Dual-channel NC interlocks -> force-guided safety relay ({sto_targets})",
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-ACT",
            "name": "Switched Actuator & Thermal-Cutoff Bus",
            "nominal_rating": "De-energized upstream by KSAFE1 + series 40 C mechanical thermal fuse",
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-PASSIVE",
            "name": "Continuous Odor Vent & Passive Mechanical Safety",
            "nominal_rating": odor_blower_spec,
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-LOGIC",
            "name": "Isolated 5 V Non-Safety MCU Logic",
            "nominal_rating": "5 V DC non-safety sequencing only; cannot bypass KSAFE1 or mechanical stops",
            "safety_isolated": False,
        },
    ]

    rst1_spec = (
        "Dual-NO (2 isolated NO blocks) button mounted where the whole tunnel is in view: Block 1 resets KEST1 as it is let go "
        "(so a held or shorted button cannot reset it), and Block 2 closes KSAFE1 on a second press with the tunnel clear."
        if is_commercial
        else "NO button in the KEST1 start loop, mounted where the whole deck is in view. KEST1 acts as the button is let go, so a held or shorted button cannot reset it."
    )
    components: list[dict[str, Any]] = [
        {"id": "PSU1", "label": psu_label, "domain": "DOM-SUPPLY", "safety_role": "power_source", "spec": supply_spec, "hardware_status": "unmeasured"},
        {"id": "OCC1", "label": "Dual-NC Occupancy Pad" if is_commercial else "Dual-NC Deck Switches", "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": occupancy_spec, "hardware_status": "unmeasured"},
        {"id": guard_id, "label": guard_label, "domain": "DOM-ESTOP", "safety_role": "hardware_cutoff", "spec": guard_spec, "hardware_status": "unmeasured"},
        {"id": "KSAFE1", "label": "Force-Guided STO Relay", "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": f"Dual-channel redundant NO contactors cutting actuator bus independently of MCU{relay_restart}", "hardware_status": "unmeasured"},
        {"id": "KEST1", "label": "E-Stop Relay, Manual Start", "domain": "DOM-ESTOP", "safety_role": "hardware_cutoff", "spec": f"Dual-channel force-guided relay. Its contacts carry the feed to {load_relays}, so the E-stop cuts every actuator. It re-closes only when RST1 is pressed and let go with both channels healthy", "hardware_status": "unmeasured"},
        {"id": "RST1", "label": "Press-and-Release Reset", "domain": "DOM-ESTOP", "safety_role": "manual_reset", "spec": rst1_spec, "hardware_status": "unmeasured"},
    ]
    if fold_switch:
        # It opens KSAFE1 directly. Only the E-stop needs the reset.
        fold_id, fold_label, fold_spec = fold_switch
        components.append(
            {"id": fold_id, "label": fold_label, "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": fold_spec, "hardware_status": "unmeasured"},
        )
    if belt_id:
        components.extend(
            [
                {"id": "WKEY1", "label": "Tethered Walk Key", "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": "Key on a cord clipped to the dog's harness. With it in, two NO contacts enable KWALK1 and two NC contacts hold KSAFE1 open, so only the belt can run", "hardware_status": "unmeasured"},
                {"id": "KWALK1", "label": "Walk-Mode Belt Relay", "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": f"Dual-channel force-guided relay supplied by KEST1 and feeding only {walk_loads}. It closes when the walk key is in and every command is off, and opens when the key is pulled", "hardware_status": "unmeasured"},
            ]
        )
    components.append(
        {"id": "TFUSE1", "label": "40 C Thermal Cutoff", "domain": "DOM-ACT", "safety_role": "hardware_cutoff", "spec": "Series mechanical bimetallic snap-action fuse on rinse heater", "hardware_status": "unmeasured"}
    )
    for aid, alabel, aspec in actuators:
        components.append(
            {"id": aid, "label": alabel, "domain": "DOM-ACT", "safety_role": "actuator", "spec": aspec, "hardware_status": "unmeasured"}
        )
    led_spec = (
        "MCU1 lights it on a stopped blower, clogged filter, status-wire or EDM fault"
        if {"FAN1", "DP1"} <= set(reports)
        else "MCU1 lights it on a stopped blower, status-wire or EDM fault"
        if "FAN1" in reports
        else STATUS_PARTS["LED1"][1]
    )
    status_parts = [
        {
            "id": pid,
            "label": label,
            "domain": "DOM-LOGIC",
            "safety_role": "logic_non_safety",
            "spec": led_spec if pid == "LED1" else spec,
            "hardware_status": "unmeasured",
        }
        for pid, (label, spec) in STATUS_PARTS.items() if pid in reports
    ]
    extra_passive = (
        [{"id": belt_brake_element[0], "label": belt_brake_element[1], "domain": "DOM-PASSIVE", "safety_role": "passive_mechanical", "spec": belt_brake_element[2], "hardware_status": "unmeasured"}]
        if belt_brake_element is not None
        else []
    )
    components.extend(
        [
            {"id": "FAN1", "label": "Carbon Plenum Blower", "domain": "DOM-PASSIVE", "safety_role": "actuator", "spec": odor_blower_spec, "hardware_status": "unmeasured"},
            {"id": passive_element[0], "label": passive_element[1], "domain": "DOM-PASSIVE", "safety_role": "passive_mechanical", "spec": passive_element[2], "hardware_status": "unmeasured"},
            *extra_passive,
            {"id": "MCU1", "label": "Non-Safety Cycle MCU", "domain": "DOM-LOGIC", "safety_role": "logic_non_safety", "spec": "Phase sequencing & telemetry only; zero override authority over KSAFE1", "hardware_status": "unmeasured"},
            {"id": "KCMD1", "label": "Command-Off Relay 1 (FG)", "domain": "DOM-LOGIC", "safety_role": "logic_non_safety", "spec": f"IEC 61810-3 force-guided relay 1 on an isolated diode-OR of every MCU1 command output, with an NC contact in series with KCMD2 in each start loop and a forcibly-guided NO EDM contact (33-34) read by MCU1. While a command is on, {load_relays} cannot close. It cannot close a relay or hold one closed. Commands are steady, since a relay could miss a pulsed one", "hardware_status": "unmeasured"},
            {"id": "KCMD2", "label": "Command-Off Relay 2 (FG)", "domain": "DOM-LOGIC", "safety_role": "logic_non_safety", "spec": f"Second independent IEC 61810-3 force-guided relay on its own diode-OR of every MCU1 command output, with its NC contact in series with KCMD1 in each start loop and a forcibly-guided NO EDM contact (33-34) read by MCU1. If either KCMD1 or KCMD2 welds shut, the other still blocks {load_relays} from restarting while MCU1 latches LED1 within {SKEW_MS} ms", "hardware_status": "unmeasured"},
            *status_parts,
        ]
    )

    links = [
        ("PWR", "PSU1", "KEST1", "power_supply", "Isolated DC Bus"),
        ("OCC", "OCC1", "KSAFE1", "safety_sto", "Dual-NC Occupied Cut"),
        ("INT2", guard_id, "KEST1", "safety_sto", "Series Hardware Trip"),
        ("THERM", "KSAFE1", "TFUSE1", "safety_sto", "Switched Wash Rail"),
        ("FAN", "PSU1", "FAN1", "power_supply", "Dedicated Odor Rail"),
        ("PASS", passive_link_from, passive_element[0], "mechanical_link", passive_link_label),
        *(
            (f"CMD{idx if idx > 1 else ''}", "MCU1", aid, "non_safety_cmd", "Non-Safety Enable")
            for idx, (aid, _lbl, _sp) in enumerate(actuators, start=1)
        ),
        ("SENSE", "MCU1", "KCMD1", "non_safety_cmd", "Command Sense 1"),
        ("SENSE2", "MCU1", "KCMD2", "non_safety_cmd", "Command Sense 2"),
        ("INH1", "KCMD1", "KSAFE1", "start_inhibit", "KCMD1 Blocks Start"),
        ("INH1B", "KCMD2", "KSAFE1", "start_inhibit", "KCMD2 Blocks Start"),
        ("RST", "RST1", "KEST1", "manual_reset", "Manual Reset"),
        ("EFEED1", "KEST1", "KSAFE1", "safety_sto", "Feed After E-Stop"),
    ]
    if fold_switch:
        links.append(("FOLD", fold_switch[0], "KSAFE1", "safety_sto", "Deck Folded Cut"))
    if is_commercial:
        links.append(("RST2", "RST1", "KSAFE1", "manual_reset", "Tunnel-Clear Reset"))
    if belt_id:
        links += [
            ("WKEY1", "WKEY1", "KSAFE1", "safety_sto", "Key In: Wash Cut"),
            ("WKEY2", "WKEY1", "KWALK1", "safety_sto", "Key Out: Belt Cut"),
            ("EFEED2", "KEST1", "KWALK1", "safety_sto", "Feed After E-Stop"),
            ("INH2", "KCMD1", "KWALK1", "start_inhibit", "KCMD1 Blocks Walk"),
            ("INH2B", "KCMD2", "KWALK1", "start_inhibit", "KCMD2 Blocks Walk"),
            ("WALK", "KWALK1", belt_id, "switched_actuator", "Walk-Mode Power"),
        ]
    if has_brake:
        if belt_brake_element is not None:
            links.append(("PASS2", belt_id, brake_id, "mechanical_link", "Zero-Power Brake"))
        links += [
            ("BRAKE1", "KSAFE1", brake_id, "switched_actuator", "Brake Release"),
            ("BRAKE2", "KWALK1", brake_id, "switched_actuator", "Walk-Mode Brake Release"),
            ("BRAKE3", belt_id, brake_id, "non_safety_cmd", "Released Only While Running"),
        ]
    for pid in reports:
        suffix, label = STATUS_NETS[pid]
        links.append((suffix, *(("MCU1", pid) if pid == "LED1" else (pid, "MCU1")), "status_signal", label))
    nets: list[dict[str, Any]] = [
        {"net_id": f"NET-{code}-{suffix}", "from_id": from_id, "to_id": to_id, "signal_type": signal, "label": label}
        for suffix, from_id, to_id, signal, label in links
    ]
    for idx, (aid, _lbl, _sp) in enumerate(actuators):
        src_id = "TFUSE1" if idx == len(actuators) - 1 else "KSAFE1"
        nets.append(
            {"net_id": f"NET-{code}-ACT{idx+1}", "from_id": src_id, "to_id": aid, "signal_type": "switched_actuator", "label": "STO-Gated Power"}
        )

    fmea = [
        {
            "fault_id": f"FMEA-{code}-01",
            "scenario": "Frozen MCU commands wash/waste cycle while dog stands on deck",
            "affected_components": ["MCU1", "OCC1", "KSAFE1"],
            "hardware_mitigation": "Dual-NC occupancy switches open KSAFE1 coil upstream of actuators; zero software path can energize scraper, gate, or wash manifold."
            + (f" KWALK1 can feed only {walk_loads}, and only with the walk key in." if belt_id else ""),
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-02",
            "scenario": "Paw or tail approaches belt/roller pinch boundary",
            "affected_components": [guard_id, "KEST1", actuators[0][0]],
            "hardware_mitigation": f"Covered roller aprons + <= {profile['mechanics']['slat_gap_mm']} mm slat gap + hardware trip ({guard_label}) opens KEST1 immediately.",
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-03",
            "scenario": mains_loss_scenario,
            "affected_components": ["PSU1", "KEST1", passive_element[0], *([belt_brake_element[0]] if belt_brake_element is not None else [])],
            "hardware_mitigation": (
                f"KEST1 drops open passively; {passive_element[1]} and {belt_brake_element[1]} ({belt_brake_element[0]}) engage mechanical safe state with zero stored downward crush hazard. "
                if belt_brake_element is not None
                else f"KEST1 drops open passively; {passive_element[1]} engages mechanical safe state with zero stored downward crush hazard. "
            ) + "When power returns, KEST1 stays open until RST1 is pressed and let go.",
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-04",
            "scenario": "Rinse heater MOSFET shorts closed (over-temperature risk)",
            "affected_components": ["TFUSE1", actuators[-1][0], "TEMP1"],
            "hardware_mitigation": f"TFUSE1 is a mechanical cutoff in the heater's own supply. It opens by {THERMAL_CUTOFF_LIMIT_C} C whatever TEMP1 reads.",
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-05",
            "scenario": fmea_extra["scenario"],
            "affected_components": list(fmea_extra["affected_components"]),
            "hardware_mitigation": fmea_extra["hardware_mitigation"],
            "residual_risk": "medium_odor_or_service_notice",
            "hardware_status": "unmeasured",
        },
    ]
    more_faults: list[tuple[str, list[str], str]] = []
    if not is_commercial:
        more_faults.append(
            (
                "Pad contact bounces or the dog hops while an actuator command is stuck on",
                ["OCC1", "KCMD1", "KCMD2", "KSAFE1"],
                f"The first open contact commits the KSAFE1 drop, and KCMD1 and KCMD2 in series keep KSAFE1 open while the command stays on. With every command off, KSAFE1 re-closes after {RESTART_DWELL_MS} ms with every input healthy, twice the airborne time of an assumed 0.30 m hop.",
            )
        )
    more_faults.append(
        (
            f"{'Pull cord' if is_commercial else 'Latching E-stop'} is released while an actuator command is stuck on",
            [guard_id, "RST1", "KEST1", "KCMD1", "KCMD2"],
            f"KEST1 stays open until RST1 is pressed and let go. KCMD1 and KCMD2 in series then keep {load_relays} open until every command is off.",
        )
    )
    if belt_id:
        more_faults.append(
            (
                "Dog leaves the moving belt, or the walk key is pulled, while the belt command is stuck on",
                ["WKEY1", "KWALK1", "KCMD1", "KCMD2", belt_id],
                f"Pulling the walk key opens KWALK1 and cuts {belt_id}. KCMD1 and KCMD2 in series keep KSAFE1 and KWALK1 open until the command is off, so neither relay can restart the belt.",
            )
        )
    brake_faults: list[tuple[str, list[str], str]] = []
    if has_brake:
        brake_faults = [
            (
                "Charge stored in the belt motor keeps its supply up after a relay opens",
                [belt_id, brake_id, "KSAFE1", "KWALK1"],
                f"{brake_id} has its own KSAFE1 and KWALK1 contacts, so {belt_id} cannot hold it open. With a varistor across its coil, it grips about {BRAKE_GRIP_MS} ms after its contact opens. A plain diode there would make it far slower.",
            ),
            (
                "The motor's brake output sticks on, so the brake stays released while the belt is stopped",
                [belt_id, brake_id, "OCC1", "WKEY1"],
                f"{brake_id} still loses power when KSAFE1 and KWALK1 open, so it grips when a dog steps on or the walk key is pulled. With the key in, the stopped belt can roll.",
            ),
        ]
    kcmd_weld_fault = (
        "One of KCMD1 or KCMD2 welds its NC contact shut while an actuator command is stuck on",
        ["KCMD1", "KCMD2", "KSAFE1", *(("KWALK1",) if belt_id else ()), "MCU1", "LED1"],
        f"KCMD1 and KCMD2 are independent IEC 61810-3 force-guided relays with NC contacts in series in every start loop. If either welds shut, the other still holds {load_relays} open until the stuck command goes off, and the welded relay's mechanically linked NO EDM contact (33-34) cannot close so MCU1 latches LED1 and cuts commands within {SKEW_MS} ms.",
    )
    if is_commercial:
        # Preserve published FMEA-D06-08 for KCMD1/KCMD2 weld and append D06 brake faults as FMEA-D06-09..10.
        more_faults.append(kcmd_weld_fault)
        more_faults.extend(brake_faults)
    else:
        more_faults.extend(brake_faults)
        more_faults.append(kcmd_weld_fault)
    # Only the wash rules stand between these faults and a load that starts by itself. A relay still stops it.
    rule_faults: list[tuple[str, list[str], str]] = []
    if switches:
        visit_clause = (
            f"after KSAFE1 or KWALK1 has closed once and then KSAFE1 has stayed open for {VISIT_MS // 1000} s with KEST1 closed"
            if is_commercial
            else f"after KSAFE1 has been open for {VISIT_MS // 1000} s with KEST1 closed{' and STOW1 showing the deck down' if fold_switch else ''}"
        )
        rule_faults.append(
            (
                f"A reset, a power cut{', a lowered deck' if fold_switch else ''} or a broken or shorted status wire looks like a dog leaving, so a wash starts",
                ["MCU1", "LED1", *switches],
                f"Software only. MCU1 starts a wash only {visit_clause}. Each relay"
                f"{' and STOW1' if fold_switch else ''} reports a complementary NO/NC pair; any broken or shorted-to-24V wire makes the pair disagree, "
                f"wiping the visit, lighting LED1 and latching washes off within {SKEW_MS} ms until power is cycled. A dog on the deck still opens KSAFE1.",
            )
        )
    if "DIAL1" in reports:
        rule_faults.append(
            (
                "The walk key goes in while DIAL1 is still turned up",
                ["DIAL1", "WKEY1", "KWALK1", "MCU1", belt_id],
                f"Software only. MCU1 starts {belt_id} only after DIAL1 has been at zero with KWALK1 closed, and a broken DIAL1 wire reads zero. "
                f"Pulling the walk key or pressing the E-stop still stops {belt_id}.",
            )
        )
    service_faults: list[tuple[str, list[str], str]] = []
    if is_commercial and "FAN1" in reports:
        service_faults.append(
            (
                "120 CFM exhaust blower stalls during potty pause or wash",
                ["FAN1", "LED1", passive_element[0]],
                "FAN1 reports its speed. When it stops, MCU1 lights LED1 and starts no new wash while UV_SH and closed tunnel flanks slow vapor escape.",
            )
        )
    # No relay or rule notices this one, so the owner has to look for it.
    hidden_faults: list[tuple[str, list[str], str]] = []
    if not is_commercial:
        hidden_faults.append(
            (
                "A deck switch sticks closed, or hair, dirt or a stiff cable keeps a corner of the deck from sinking",
                ["OCC1", "KSAFE1", "MCU1"],
                "Nothing detects this. A dog that opens no switch starts no wash, but one that is seen first and then stands over the "
                f"fault for {(CLEAR_MS + RESTART_DWELL_MS) // 1000} s can be caught by one. Pressing each corner on its own before use "
                "finds it: KSAFE1 has to drop every time.",
            )
        )
    for faults, residual_risk in (
        (more_faults, "low_pending_bench_proof"),
        (rule_faults, "medium_software_only"),
        (service_faults, "medium_odor_or_service_notice"),
        (hidden_faults, "medium_needs_manual_check"),
    ):
        for scenario, affected, mitigation in faults:
            fmea.append(
                {
                    "fault_id": f"FMEA-{code}-{len(fmea) + 1:02d}",
                    "scenario": scenario,
                    "affected_components": affected,
                    "hardware_mitigation": mitigation,
                    "residual_risk": residual_risk,
                    "hardware_status": "unmeasured",
                }
            )

    ctp03_criteria = (
        "Zero unintended coast/crush on AC plug pull; passive brake/seal holds; rail stays at 0 V after power returns "
        "and after the E-stop is released, until RST1 is pressed and let go"
    )
    ctp03_parts = ["PSU1", passive_element[0], *([belt_brake_element[0]] if belt_brake_element is not None else []), "KEST1", "RST1"]
    if belt_id:
        ctp03_criteria += "; pulling the walk key stops the belt"
        ctp03_parts += ["WKEY1", "KWALK1"]
    ctp = [
        {"test_id": "CTP-01", "title": "Occupancy Interlock Zero-Motion Proof", "target_criteria": f"Wash/gate actuator rail reads 0 V within <= {STO_DROP_LIMIT_MS} ms under {OCCUPANCY_TEST_KG} kg dummy load while MCU commands wash{ctp01_restart}", "verified_components": ["OCC1", "KSAFE1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-02", "title": "Paw/Tail Pinch & Slat-Gap Gauge Proof", "target_criteria": f"<= {profile['mechanics']['slat_gap_mm']} mm slat gap gauge pass + covered roller apron probe clearance", "verified_components": [guard_id, actuators[0][0]], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-03", "title": "Mains Power-Loss Safe-Stop Proof", "target_criteria": ctp03_criteria, "verified_components": ctp03_parts, "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-04", "title": "40 C Thermal Cutoff & Splash Barrier Proof", "target_criteria": f"Series thermal fuse trips <= {THERMAL_CUTOFF_LIMIT_C} C on forced heater fault; zero liquid ingress into PSU bay", "verified_components": ["TFUSE1", actuators[-1][0]], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-05", "title": "Negative-Pressure Odor Capture Proof", "target_criteria": f"Inward smoke-tracer draw into carbon plenum at rated {profile['odor_and_hygiene']['negative_pressure_fan_cfm']:.0f} CFM target", "verified_components": ["FAN1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-06", "title": "Tip/Slide & Anchor Structural Load Proof", "target_criteria": f"Static 1.5x max dog load ({profile['canine_envelope']['max_dog_mass_kg'] * 1.5:.1f} kg) with < 3 deg tilt ({profile['safety_architecture']['anchoring_method']})", "verified_components": [passive_element[0]], "hardware_status": "unmeasured", "bench_measurements": []},
    ]

    return {
        "schema": SAFETY_WIRING_SCHEMA,
        "schema_version": 1,
        "machine_id": mid,
        "code": code,
        "display_name": profile["display_name"],
        "architecture_class": arch_class,
        "schematic_svg_path": f"docs/schematics/{mid}_safety_schematic.svg",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "power_domains": domains,
        "components": components,
        "nets": nets,
        "single_fault_fmea": fmea,
        "ctp_traceability": ctp,
    }


def _build_d05_passive_blueprint(profile: dict[str, Any]) -> dict[str, Any]:
    """Build 0 W purely mechanical energy-flow safety netlist for D05."""
    domains = [
        {
            "domain_id": "DOM-KINETIC",
            "name": "Dog-Powered Kinetic Drive Domain (0 W)",
            "nominal_rating": "0 V, 0 W — dog stride drives curved slat-mill against passive eddy-current flywheel",
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-MECH-INT",
            "name": "Deck-Weight Mechanical Occupancy Interlock",
            "nominal_rating": "4x 25 N preload springs drive CNC POM-C cam physically blocking pedal shaft when occupied",
            "safety_isolated": True,
        },
        {
            "domain_id": "DOM-WASTE-SEAL",
            "name": "Spring-Closed Airtight Waste Trapdoor & Passive Charcoal",
            "nominal_rating": "Foot-pedal crank + torsion return spring + gravity urine siphon + 0.9 kg charcoal chimney",
            "safety_isolated": True,
        },
    ]
    components = [
        {"id": "PAW_DRV", "label": "Dog-Paced Curved Slat Deck", "domain": "DOM-KINETIC", "safety_role": "passive_mechanical", "spec": "42 curved elastomer slats (<= 3.5 mm gap), 0 motors, instant stop when dog pauses", "hardware_status": "unmeasured"},
        {"id": "EDDY1", "label": "Copper Eddy-Current Brake", "domain": "DOM-KINETIC", "safety_role": "passive_mechanical", "spec": "6 mm C110 copper flywheel + adjustable neodymium drag caliper (self-limiting speed)", "hardware_status": "unmeasured"},
        {"id": "WT_SPR", "label": "25 N Deck-Weight Springs", "domain": "DOM-MECH-INT", "safety_role": "passive_mechanical", "spec": "4x compression springs sense >= 4 kg dog weight on deck without electronics", "hardware_status": "unmeasured"},
        {"id": "CAM_LCK", "label": "POM-C Mechanical Latch Cam", "domain": "DOM-MECH-INT", "safety_role": "passive_mechanical", "spec": "10 mm CNC POM-C latch physically blocks foot-pedal rotation whenever deck is loaded", "hardware_status": "unmeasured"},
        {"id": "PEDAL1", "label": "Mechanical Foot-Pedal Crank", "domain": "DOM-WASTE-SEAL", "safety_role": "actuator", "spec": "Owner-actuated 6061-T6 crank linkage rotating airtight waste drum", "hardware_status": "unmeasured"},
        {"id": "DRUM1", "label": "Spring-Closed Rotary Drum", "domain": "DOM-WASTE-SEAL", "safety_role": "passive_mechanical", "spec": "EPDM-gasketed rotary trapdoor returned closed by dual stainless torsion springs", "hardware_status": "unmeasured"},
        {"id": "CHAR1", "label": "0.9 kg Charcoal Chimney", "domain": "DOM-WASTE-SEAL", "safety_role": "passive_mechanical", "spec": "Passive diffusion charcoal odor vent + gravity siphon urine trap (0 CFM, 0 W)", "hardware_status": "unmeasured"},
    ]
    nets = [
        {"net_id": "NET-D05-K1", "from_id": "PAW_DRV", "to_id": "EDDY1", "signal_type": "mechanical_link", "label": "Passive Eddy Drag"},
        {"net_id": "NET-D05-M1", "from_id": "PAW_DRV", "to_id": "WT_SPR", "signal_type": "mechanical_link", "label": "Dog Load Deflection"},
        {"net_id": "NET-D05-M2", "from_id": "WT_SPR", "to_id": "CAM_LCK", "signal_type": "safety_sto", "label": "Physical Latch Engage"},
        {"net_id": "NET-D05-M3", "from_id": "CAM_LCK", "to_id": "PEDAL1", "signal_type": "safety_sto", "label": "Blocks Pedal Shaft"},
        {"net_id": "NET-D05-W1", "from_id": "PEDAL1", "to_id": "DRUM1", "signal_type": "mechanical_link", "label": "Manual Dump Stroke"},
        {"net_id": "NET-D05-W2", "from_id": "DRUM1", "to_id": "CHAR1", "signal_type": "mechanical_link", "label": "Sealed Drop & Vent"},
    ]
    fmea = [
        {"fault_id": "FMEA-D05-01", "scenario": "Owner steps on foot pedal while dog is still standing on deck", "affected_components": ["WT_SPR", "CAM_LCK", "PEDAL1"], "hardware_mitigation": "Deck deflection engages 10 mm POM-C mechanical latch cam directly onto pedal shaft, physically preventing drum rotation.", "residual_risk": "low_pending_bench_proof", "hardware_status": "unmeasured"},
        {"fault_id": "FMEA-D05-02", "scenario": "Whole-house electrical power outage", "affected_components": ["PAW_DRV", "DRUM1", "CHAR1"], "hardware_mitigation": "0 W purely mechanical design has zero electrical dependencies and operates normally.", "residual_risk": "none_electrical", "hardware_status": "unmeasured"},
        {"fault_id": "FMEA-D05-03", "scenario": "Dog accelerates rapidly or abruptly stops trotting", "affected_components": ["PAW_DRV", "EDDY1"], "hardware_mitigation": "Velocity-proportional eddy-current drag smoothly damps overspeed while dog-paced inertia stops naturally without dragging paws.", "residual_risk": "low_pending_bench_proof", "hardware_status": "unmeasured"},
        {"fault_id": "FMEA-D05-04", "scenario": "Owner releases foot pedal mid-stroke", "affected_components": ["PEDAL1", "DRUM1"], "hardware_mitigation": "Dual stainless torsion return springs automatically snap the EPDM-gasketed rotary drum back to sealed closed position.", "residual_risk": "low_pending_bench_proof", "hardware_status": "unmeasured"},
        {"fault_id": "FMEA-D05-05", "scenario": "Charcoal bed saturation over weeks without active fan", "affected_components": ["CHAR1", "DRUM1"], "hardware_mitigation": "Gasketed drum + gravity urine siphon trap remain primary odor barriers; top-lift cartridge enables tool-free charcoal media swap.", "residual_risk": "medium_odor_or_service_notice", "hardware_status": "unmeasured"},
    ]
    ctp = [
        {"test_id": "CTP-01", "title": "Mechanical Weight-Latch Lockout Proof", "target_criteria": "Pedal resists 150 N foot force without rotating drum under 5 kg dummy deck load", "verified_components": ["WT_SPR", "CAM_LCK", "PEDAL1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-02", "title": "Slat-Gap & Roller Shroud Pinch Proof", "target_criteria": "<= 3.5 mm slat gap gauge pass + zero exposed roller nip points", "verified_components": ["PAW_DRV"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-03", "title": "Torsion-Spring Fail-Closed Seal Proof", "target_criteria": "Rotary drum returns flush against EPDM gasket in <= 0.5 s on pedal release", "verified_components": ["DRUM1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-04", "title": "Manual Squeegee Washdown Containment Proof", "target_criteria": "Zero liquid leakage past sloped birch/stainless drip tray during 500 mL rinse test", "verified_components": ["DRUM1", "CHAR1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-05", "title": "Passive Siphon & Charcoal Odor Seal Proof", "target_criteria": "Water-seal urine siphon holds airtight barrier and charcoal cartridge swaps tool-free", "verified_components": ["CHAR1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-06", "title": "Tip/Slide & Eddy-Brake Thermal Proof", "target_criteria": "Static 67.5 kg proof load (< 3 deg tilt) and eddy copper disc stays <= 45 C during 20 min spin", "verified_components": ["EDDY1", "PAW_DRV"], "hardware_status": "unmeasured", "bench_measurements": []},
    ]
    return {
        "schema": SAFETY_WIRING_SCHEMA,
        "schema_version": 1,
        "machine_id": "d05",
        "code": "D05",
        "display_name": profile["display_name"],
        "architecture_class": "zero_electronics_pure_mechanical_interlock",
        "schematic_svg_path": "docs/schematics/d05_safety_schematic.svg",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "power_domains": domains,
        "components": components,
        "nets": nets,
        "single_fault_fmea": fmea,
        "ctp_traceability": ctp,
    }


def build_safety_wiring(machine_id: str, profile: dict[str, Any]) -> dict[str, Any]:
    if machine_id == "d01":
        nl = _powered_blueprint(
            "d01",
            profile,
            arch_class="dual_channel_24v_sto_rear_dock",
            supply_spec="120 V AC GFCI outlet -> 5 A fuse -> IEC Class II 24 V DC 10 A SELV PSU (UL 62368-1 ES1)",
            occupancy_spec=deck_switches.describe("d01"),
            extra_interlock=("PAW1", "Roller Apron & E-Stop", "Dual-NC covered apron reed + latching E-stop button"),
            actuators=[
                ("GATE_M", "Rotary Drum Gearmotor", "24 V DC planetary drive cycling silicone-gasketed rear waste drum"),
                ("WASH_V", "Under-Dock Rinse Valve", "24 V NC solenoid + warm rinse heater downstream of 40 C thermal fuse"),
            ],
            odor_blower_spec="24 V 45 CFM brushless blower drawing through 1.2 kg activated-carbon bed",
            passive_element=("SPR_BRK", "Spring Gate + Mag Brake", "Spring return seals drum closed + passive magnetic deck drag on power loss"),
            passive_link_from="GATE_M",
            passive_link_label="Fail-Safe Gate Hold",
            fmea_extra={
                "scenario": "45 CFM carbon fan stalls during potty pause",
                "affected_components": ["FAN1", "LED1", "SPR_BRK"],
                "hardware_mitigation": "FAN1 reports its speed, so MCU1 lights LED1 when it stops. The spring-closed gasketed rotary drum retains primary mechanical seal.",
            },
            reports=("FAN1", "LED1"),
        )
    elif machine_id == "d02":
        nl = _powered_blueprint(
            "d02",
            profile,
            arch_class="dual_channel_24v_sto_underdeck_washdown",
            supply_spec="120 V AC GFCI outlet -> 5 A fuse -> IEC Class II 24 V DC 12 A SELV PSU (UL 62368-1 ES1)",
            occupancy_spec=deck_switches.describe("d02"),
            extra_interlock=("PAW1", "Paw/Tail Apron & E-Stop", "Front/rear roller apron NC switches + latching E-stop mushroom"),
            actuators=[
                ("BELT_M", "Soft-Start Belt Motor", "Torque-limited 24 V brushless belt drive (<= 1.8 m/s) with spring-applied brake"),
                ("SCRP_M", "Under-Deck Scraper Actuator", "24 V linear/rotary scraper strictly below walking deck (0.00 kg overhead)"),
                ("WASH_V", "Under-Deck Rinse & Air-Knife", "24 V NC wash solenoid + heater downstream of 40 C bimetallic cutoff"),
            ],
            odor_blower_spec="Continuous 55 CFM brushless blower pulling negative pressure across 1.8 kg carbon sump",
            passive_element=("SPR_BRK", "Zero-Power Spring Brake", f"Spring-applied brake that needs 24 V to release. It grips about {BRAKE_GRIP_MS} ms after losing power, then holds the belt at 0.00 m/s"),
            passive_link_from="BELT_M",
            passive_link_label="Zero-Power Brake",
            fmea_extra={
                "scenario": "55 CFM sump blower stalls or carbon filter clogs",
                "affected_components": ["FAN1", "DP1", "LED1", "SCRP_M"],
                "hardware_mitigation": "FAN1 reports its speed and DP1 a clogged filter. After either, MCU1 lights LED1 and starts no new wash, while enclosed lower sump and sealed bagger drawer slow vapor escape.",
            },
            reports=("FAN1", "DP1", "DIAL1", "LED1"),
            belt_brake=True,
        )
    elif machine_id == "d03":
        nl = _powered_blueprint(
            "d03",
            profile,
            arch_class="dual_channel_24v_sto_wall_foldaway",
            supply_spec="120 V AC GFCI outlet -> 5 A fuse -> IEC Class II 24 V DC 8 A SELV wall-cabinet PSU (UL 62368-1 ES1)",
            occupancy_spec=deck_switches.describe("d03"),
            extra_interlock=("PAW1", "Roller Apron & E-Stop", "Dual-NC covered apron reed + latching E-stop button on the cabinet side, in reach with the deck up or down"),
            fold_switch=("STOW1", "Deck Fold-Stow NC/NO Switch", "Positive-opening 3NC+1NO switch cuts rotary gate & rinse whenever deck lifts from floor latch. Its complementary AUX_NC and AUX_NO contacts tell MCU1 whether the deck is down or lifted"),
            actuators=[
                ("GATE_M", "Compact Drum Gearmotor", "24 V DC rotary trapdoor drive ahead of wall cabinet"),
                ("MIST_V", "Compact Mist-Rinse Valve", "24 V NC mist valve downstream of 40 C mechanical thermal cutoff"),
            ],
            odor_blower_spec="40 CFM vertical wall-cabinet blower drawing through 1.4 kg activated-carbon tower",
            passive_element=("STRUT1", "Lift Springs + Floor Latch", "Pull-type gas springs above the deck hold it up and damp its fold + positive mechanical floor latch"),
            passive_link_from="STOW1",
            passive_link_label="Damped Fold & Latch",
            fmea_extra={
                "scenario": "Deck unlatched or folded upward mid-rinse",
                "affected_components": ["STOW1", "KSAFE1", "STRUT1"],
                "hardware_mitigation": "STOW1 positive-opening NC switch drops KSAFE1 immediately; the damped pull-type springs control fold velocity, and one alone still holds the folded deck up.",
            },
        )
    elif machine_id == "d04":
        nl = _powered_blueprint(
            "d04",
            profile,
            arch_class="dual_channel_24v_sto_enclosed_pod",
            supply_spec="120 V AC GFCI outlet -> 6 A fuse -> IEC Class II 24 V DC 12 A SELV PSU (UL 62368-1 ES1)",
            occupancy_spec=f"{deck_switches.describe('d04')}. A light beam across the open portal opens KSAFE1 too",
            extra_interlock=("PORT1", "Open-Portal Guard & E-Stop", "Permanently open walk-in portal (no locking door) + side latching E-stop"),
            actuators=[
                ("GATE_M", "Booth Rotary Seal Drive", "24 V DC rotary drum below self-rinsing grate"),
                ("WASH_V", "Wall & Grate Wash Manifold", "24 V NC wash valves + warm breeze heater downstream of 40 C cutoff"),
            ],
            odor_blower_spec="80 CFM rooftop dual-stage HEPA + 2.5 kg carbon turret blower",
            passive_element=("LOUV1", "Fail-Open Exhaust Louver", "Spring-return rooftop damper fails OPEN on power loss for passive ventilation (1.15 kg overhead -> Tier B)"),
            passive_link_from="FAN1",
            passive_link_label="Fail-Open Vent Link",
            fmea_extra={
                "scenario": "80 CFM turret fan loses power while dog is inside booth",
                "affected_components": ["FAN1", "LOUV1", "PORT1"],
                "hardware_mitigation": "Fail-open spring louver opens top vent and permanently open walk-in front portal ensures natural airflow and free exit.",
            },
        )
    elif machine_id == "d05":
        nl = _build_d05_passive_blueprint(profile)
    elif machine_id == "d06":
        nl = _powered_blueprint(
            "d06",
            profile,
            arch_class="industrial_240v_sto_commercial_tunnel",
            supply_spec="240 V AC commercial GFCI washdown breaker -> 10 A fuse -> isolated 48 V DC 10 A + 24 V DC 20 A industrial safety PSU",
            occupancy_spec="Dual IP67 entry/exit light curtains + dual floor weight pads in series on industrial STO contactor",
            extra_interlock=("PULL1", "Dual-End E-Stop Pull Cords", "Positive-opening emergency pull-cord switches spanning both tunnel ends"),
            actuators=[
                ("CONV_M", "Heavy Conveyor Motor", "48 V industrial washdown slat conveyor drive (<= 2.2 m/s, <= 65 kg dogs) with 16 N*m spring-applied brake"),
                ("MAC_P", "Plumbed Macerator & Flush", "Sanitary P-trap flush solenoid and macerator drain pump"),
                ("UVC_H", "Interlocked UV-C & Hot Rinse", "Overhead UV-C sanitizer hood + hot-rinse rail gated by KSAFE1 + 40 C wash cutoff"),
            ],
            odor_blower_spec="120 CFM commercial rooftop exhaust + 3.2 kg activated-carbon bank",
            passive_element=("UV_SH", "Fail-Closed UV-C Shutter", "Spring-loaded opaque stainless shutter physically blocks UV-C tube whenever KSAFE1 opens or power drops"),
            passive_link_from="UVC_H",
            passive_link_label="Fail-Closed UV Shutter",
            belt_brake_element=("SPR_BRK", "Zero-Power Conveyor Brake", f"Spring-applied 16 N*m brake that needs 24 V to release. It grips about {BRAKE_GRIP_MS} ms after losing power (unmeasured assumption), then holds the belt at 0.00 m/s"),
            fmea_extra={
                "scenario": "Dog enters tunnel while UV-C sanitize cycle is armed",
                "affected_components": ["OCC1", "KSAFE1", "UV_SH", "UVC_H"],
                "hardware_mitigation": "IP67 light curtains + weight pads open KSAFE1 directly, de-energizing UV-C ballast and snapping mechanical shutter closed.",
            },
            reports=("FAN1", "DIAL1", "LED1"),
        )
    else:
        raise SchemaValidationError(f"Unsupported machine_id for safety_wiring: {machine_id!r}")
    return validate_safety_wiring(nl, machine_id, profile)


def _validate_relays(
    src: str,
    comp_by_id: dict[str, dict[str, Any]],
    nets: list[dict[str, Any]],
    *,
    washes: bool,
    is_commercial: bool = False,
    fmea: list[dict[str, Any]] = (),
    domain_by_id: dict[str, dict[str, Any]] | None = None,
) -> None:
    """Check what feeds, opens, resets and inhibits each relay of a powered machine. `washes` if it has wash rules."""

    def sources(target: str, signal: str) -> set[str]:
        return {n["from_id"] for n in nets if n["to_id"] == target and n["signal_type"] == signal}

    def require(ok: bool, detail: str) -> None:
        if not ok:
            raise SchemaValidationError(f"{src}: {detail}")

    estops = {cid for cid, c in comp_by_id.items() if "e-stop" in c["label"].lower()} - {"KEST1"}
    belts = WALK_BELTS & comp_by_id.keys()
    load_relays = {"KSAFE1", "KWALK1"} if belts else {"KSAFE1"}
    require(load_relays <= comp_by_id.keys(), f"needs {sorted(load_relays)}")
    require(bool(estops) and "KEST1" in comp_by_id, "an E-stop needs KEST1, and a powered machine needs both")
    require("RST1" in comp_by_id, "a powered machine requires RST1 manual reset")
    cutoff_parts = {"KEST1", "KSAFE1", "OCC1", "TFUSE1", *estops, *({"KWALK1", "WKEY1"} if belts else set()), *({"STOW1"} & comp_by_id.keys())}
    for cid in sorted(cutoff_parts):
        require(
            cid in comp_by_id and comp_by_id[cid]["safety_role"] == "hardware_cutoff",
            f"safety-chain component {cid!r} must have safety_role='hardware_cutoff'",
        )
    require(
        comp_by_id["RST1"]["safety_role"] == "manual_reset"
        and (domain_by_id is None or bool(domain_by_id[comp_by_id["RST1"]["domain"]].get("safety_isolated"))),
        "RST1 must have safety_role='manual_reset' inside a safety_isolated domain",
    )
    require(
        {cid for cid, c in comp_by_id.items() if c["safety_role"] == "power_source"} == {"PSU1"},
        "powered machine must declare PSU1 as its sole power_source",
    )
    require(
        {n["from_id"] for n in nets if n["signal_type"] == "power_supply"} == {"PSU1"},
        "only PSU1 may emit power_supply nets",
    )
    require(
        {(n["to_id"], n["signal_type"]) for n in nets if n["from_id"] == "PSU1"}
        == {("KEST1", "power_supply"), ("FAN1", "power_supply")},
        "PSU1 may feed only KEST1 and FAN1",
    )
    for switch in ["OCC1", *({"STOW1"} & comp_by_id.keys())]:
        require(switch in sources("KSAFE1", "safety_sto"), f"{switch} must open KSAFE1")

    # Releasing an E-stop must not restart anything, so each one needs a relay with a manual reset.
    require(sources("KEST1", "safety_sto") == estops, f"KEST1 must be opened by {sorted(estops)} alone")
    require(
        {(n["to_id"], n["signal_type"]) for n in nets if n["from_id"] == "KEST1" and n["signal_type"] != "status_signal"}
        == {(relay, "safety_sto") for relay in load_relays},
        f"KEST1 non-status outputs must feed {sorted(load_relays)} via safety_sto alone",
    )
    expected_rst_targets = {"KEST1", "KSAFE1"} if is_commercial else {"KEST1"}
    require(
        {(n["to_id"], n["signal_type"]) for n in nets if n["from_id"] == "RST1"}
        == {(relay, "manual_reset") for relay in expected_rst_targets},
        f"RST1 must connect exclusively to {sorted(expected_rst_targets)} via manual_reset",
    )
    require(
        {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == "RST1"} == set(),
        "RST1 must have no incoming nets",
    )
    require(sources("KEST1", "manual_reset") == {"RST1"}, "KEST1 must be reset by RST1 alone")
    require(
        sources("KSAFE1", "manual_reset") == ({"RST1"} if is_commercial else set()),
        "commercial KSAFE1 must require manual_reset from RST1 alone"
        if is_commercial
        else "auto-dwell KSAFE1 must not require manual_reset",
    )
    require(all("KEST1" in sources(relay, "safety_sto") for relay in load_relays),
            f"KEST1 must feed {sorted(load_relays)}")

    # A command that is already on must never start a load when a relay closes, even if one command relay welds.
    kcmds = {"KCMD1", "KCMD2"}
    require(kcmds <= comp_by_id.keys(), "both KCMD1 and KCMD2 are required in series for single-fault command sensing")
    for kcmd in sorted(kcmds):
        require(
            {(n["to_id"], n["signal_type"]) for n in nets if n["from_id"] == kcmd and n["signal_type"] != "status_signal"}
            == {(relay, "start_inhibit") for relay in load_relays},
            f"{kcmd} must block the start of {sorted(load_relays)} alone",
        )
        require(sources(kcmd, "non_safety_cmd") == {"MCU1"}, f"{kcmd} must sense the MCU1 commands")
    require({n["from_id"] for n in nets if n["signal_type"] == "start_inhibit"} == kcmds,
            "only KCMD1 and KCMD2 may carry start_inhibit")
    # Exact incoming net sets on KEST1, KSAFE1, and (if present) KWALK1.
    expected_kest_in = {(e, "safety_sto") for e in estops} | {("PSU1", "power_supply"), ("RST1", "manual_reset")}
    require(
        {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == "KEST1"} == expected_kest_in,
        f"KEST1 incoming nets must be {sorted(expected_kest_in)} alone",
    )
    expected_ksafe_in = (
        {("KEST1", "safety_sto"), ("OCC1", "safety_sto"), ("KCMD1", "start_inhibit"), ("KCMD2", "start_inhibit")}
        | ({("WKEY1", "safety_sto")} if belts else set())
        | ({("STOW1", "safety_sto")} if "STOW1" in comp_by_id else set())
        | ({("RST1", "manual_reset")} if is_commercial else set())
    )
    require(
        {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == "KSAFE1"} == expected_ksafe_in,
        f"KSAFE1 incoming nets must be {sorted(expected_ksafe_in)} alone",
    )
    if belts:
        expected_kwalk_in = {
            ("KEST1", "safety_sto"), ("WKEY1", "safety_sto"), ("KCMD1", "start_inhibit"), ("KCMD2", "start_inhibit"),
        }
        require(
            {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == "KWALK1"} == expected_kwalk_in,
            f"KWALK1 incoming nets must be {sorted(expected_kwalk_in)} alone",
        )
    actuators = {cid for cid, c in comp_by_id.items() if c["domain"] == "DOM-ACT" and c["safety_role"] == "actuator"}
    require({n["to_id"] for n in nets if n["from_id"] == "MCU1" and n["signal_type"] != "status_signal"} == actuators | kcmds,
            "MCU1 must drive every actuator, KCMD1 and KCMD2, and nothing else")

    # Series mechanical thermal cutoff must gate the rinse/heater actuator exclusively (no parallel bypass of any signal type).
    require("TFUSE1" in comp_by_id, "powered machine requires TFUSE1 mechanical thermal cutoff")
    require(
        {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == "TFUSE1"} == {("KSAFE1", "safety_sto")},
        "TFUSE1 must be fed exclusively by KSAFE1 via safety_sto",
    )
    tfuse_out = {(n["to_id"], n["signal_type"]) for n in nets if n["from_id"] == "TFUSE1"}
    tfuse_loads = {tid for tid, stype in tfuse_out if stype == "switched_actuator"}
    require(
        len(tfuse_out) == 1 and len(tfuse_loads) == 1 and tfuse_loads <= actuators,
        f"TFUSE1 must feed exactly one DOM-ACT thermal actuator via switched_actuator alone (got {sorted(tfuse_out)})",
    )
    for act in sorted(actuators):
        all_in = {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == act}
        if act in tfuse_loads:
            expected_in = {("TFUSE1", "switched_actuator"), ("MCU1", "non_safety_cmd")}
        elif act in belts:
            expected_in = {("KSAFE1", "switched_actuator"), ("KWALK1", "switched_actuator"), ("MCU1", "non_safety_cmd")}
        else:
            expected_in = {("KSAFE1", "switched_actuator"), ("MCU1", "non_safety_cmd")}
        require(
            all_in == expected_in,
            f"{act} power feeds must be {sorted(expected_in)} alone (got {sorted(all_in)})",
        )
    expected_ksafe_out = (
        {("TFUSE1", "safety_sto")}
        | {(act, "switched_actuator") for act in (actuators - tfuse_loads)}
        | ({("SPR_BRK", "switched_actuator")} if belts else set())
    )
    require(
        {(n["to_id"], n["signal_type"]) for n in nets if n["from_id"] == "KSAFE1" and n["signal_type"] != "status_signal"}
        == expected_ksafe_out,
        f"KSAFE1 non-status outputs must be {sorted(expected_ksafe_out)} alone",
    )

    # The fault table counts on these, so each has to reach MCU1 and do nothing else.
    reporters = STATUS_PARTS.keys() & comp_by_id.keys()
    require("TEMP1" in reporters, "MCU1 needs TEMP1 to know how hot the rinse heater is")
    reported = {(n["from_id"], n["to_id"]) for n in nets if n["signal_type"] == "status_signal"}
    # The wash rules start from what the relays and the fold switch are doing; KCMD1/KCMD2 EDM runs on every powered machine.
    switches = {"KEST1", *load_relays, *({"STOW1"} & comp_by_id.keys())} if washes else set()
    wanted = {("MCU1", pid) if pid == "LED1" else (pid, "MCU1") for pid in reporters | switches | kcmds}
    require(wanted <= reported <= wanted | {("FAN1", "MCU1")}, f"{sorted(reporters | switches | kcmds)} must each be wired to MCU1 for status alone")
    require(not washes or bool(belts) == ("DIAL1" in reporters), "a walking belt needs DIAL1 to set its speed")
    require(not any(reporters & {n["from_id"], n["to_id"]} for n in nets if n["signal_type"] != "status_signal"),
            f"{sorted(reporters)} may carry nothing but status")
    # A stopped blower or clogged filter lights LED1; any machine whose fault table counts on FAN1+LED1 must wire FAN1's speed.
    blower_fault_led = "DP1" in reporters or any(
        isinstance(row, dict) and {"FAN1", "LED1"} <= set(row.get("affected_components", ()))
        for row in fmea
    )
    require(not blower_fault_led or ("FAN1", "MCU1") in reported, "LED1 shows a stopped blower, so FAN1 must report its speed")
    require("DP1" not in reporters or "LED1" in reporters, "MCU1 holds back washes when DP1 shows a clogged filter, so LED1 must say so")
    require("LED1" in reporters, "MCU1 latches a KCMD EDM or status-wire fault, so LED1 must say so")

    # A dog stands on a walking belt, so OCC1 cannot be in the circuit that lets it run.
    for belt in belts:
        require("KWALK1" in sources(belt, "switched_actuator"), f"{belt} needs a KWALK1 feed")
    # A belt motor can keep its own supply up after a relay opens, so its brake needs contacts of its own.
    brakes = {n["to_id"] for n in nets if n["signal_type"] == "switched_actuator"} - actuators
    require(brakes == ({"SPR_BRK"} if belts else set()), "a walking belt needs SPR_BRK with its own KSAFE1 and KWALK1 contacts")
    for brake in brakes:
        require(sources(brake, "switched_actuator") == load_relays, f"{brake} needs its own contact on each of {sorted(load_relays)}")
    if belts:
        fed = {n["to_id"] for n in nets if n["from_id"] == "KWALK1" and n["signal_type"] != "status_signal"}
        require(fed == belts | brakes, "KWALK1 may feed only the belt and its brake")
        require(sources("KWALK1", "safety_sto") == {"KEST1", "WKEY1"}, "KWALK1 must depend on KEST1 and WKEY1 alone")
        require(sources("KWALK1", "manual_reset") == set(), "KWALK1 must not accept manual_reset")
        require(
            {(n["from_id"], n["signal_type"]) for n in nets if n["to_id"] == "SPR_BRK"}
            == {(r, "switched_actuator") for r in load_relays}
            | {(b, "mechanical_link") for b in belts}
            | {(b, "non_safety_cmd") for b in belts},
            "SPR_BRK incoming nets must be KSAFE1/KWALK1 switched_actuator plus belt mechanical_link and non_safety_cmd alone",
        )
        require("WKEY1" in sources("KSAFE1", "safety_sto"), "an inserted walk key must open KSAFE1")


def validate_safety_wiring(
    payload: dict[str, Any],
    expected_machine_id: str,
    profile: dict[str, Any],
) -> dict[str, Any]:
    src = f"machines/{expected_machine_id}/safety-wiring.json"
    if payload.get("schema") != SAFETY_WIRING_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    if payload.get("machine_id") != expected_machine_id:
        raise SchemaValidationError(f"{src}: machine_id mismatch")
    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("bench_measurements") != []:
        raise SchemaValidationError(f"{src}: bench_measurements must remain [] until bench tests exist")

    domains = payload.get("power_domains", [])
    domain_by_id = {d["domain_id"]: d for d in domains}
    domain_ids = set(domain_by_id.keys())
    if not domain_ids:
        raise SchemaValidationError(f"{src}: power_domains cannot be empty")

    components = payload.get("components", [])
    comp_by_id: dict[str, dict[str, Any]] = {}
    roles: set[str] = set()
    for c in components:
        cid = c["id"]
        if cid in comp_by_id:
            raise SchemaValidationError(f"{src}: duplicate component id {cid!r}")
        if c["domain"] not in domain_ids:
            raise SchemaValidationError(f"{src}: component {cid!r} references unknown domain {c['domain']!r}")
        if c["safety_role"] not in VALID_SAFETY_ROLES:
            raise SchemaValidationError(f"{src}: invalid safety_role {c['safety_role']!r}")
        if c.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: component {cid!r} hardware_status must be 'unmeasured'")
        comp_by_id[cid] = c
        roles.add(c["safety_role"])
    comp_ids = set(comp_by_id.keys())

    electronics_req = bool(profile["mechanics"]["electronics_required"])
    if electronics_req:
        if "hardware_cutoff" not in roles:
            raise SchemaValidationError(f"{src}: powered machine must declare at least one hardware_cutoff")
        if "power_source" not in roles:
            raise SchemaValidationError(f"{src}: powered machine must declare a power_source")
        for c in components:
            dom = domain_by_id[c["domain"]]
            if c["safety_role"] == "hardware_cutoff" and not dom.get("safety_isolated"):
                raise SchemaValidationError(f"{src}: hardware_cutoff {c['id']!r} must reside in safety_isolated domain")
            if c["safety_role"] == "logic_non_safety" and dom.get("safety_isolated"):
                raise SchemaValidationError(f"{src}: logic_non_safety {c['id']!r} must reside in non-isolated domain")
    else:
        if "passive_mechanical" not in roles:
            raise SchemaValidationError(f"{src}: passive 0 W machine must declare passive_mechanical interlocks")
        if "logic_non_safety" in roles:
            raise SchemaValidationError(f"{src}: passive 0 W machine must not contain MCU logic_non_safety")

    valid_signal_types = {
        "manual_reset",
        "mechanical_link",
        "non_safety_cmd",
        "power_supply",
        "safety_sto",
        "start_inhibit",
        "status_signal",
        "switched_actuator",
    }
    nets = payload.get("nets", [])
    if not nets:
        raise SchemaValidationError(f"{src}: nets cannot be empty")
    for n in nets:
        nid = str(n.get("net_id", ""))
        if not NET_ID_RE.fullmatch(nid):
            raise SchemaValidationError(f"{src}: invalid net_id format {nid!r}")
        if n.get("signal_type") not in valid_signal_types:
            raise SchemaValidationError(f"{src}: net {nid!r} has invalid signal_type {n.get('signal_type')!r}")
        if n["from_id"] not in comp_ids or n["to_id"] not in comp_ids:
            raise SchemaValidationError(
                f"{src}: net {n['net_id']!r} references unknown component ({n['from_id']} -> {n['to_id']})"
            )

    if electronics_req:
        # Review Focus #3: MCU logic cannot drive hardware_cutoff; every DOM-ACT actuator
        # must be gated by a hardware_cutoff without any direct power_source bypass.
        for n in nets:
            src_comp = comp_by_id[n["from_id"]]
            src_role = src_comp["safety_role"]
            src_non_isolated = not domain_by_id[src_comp["domain"]].get("safety_isolated")
            dst_comp = comp_by_id[n["to_id"]]
            dst_isolated = bool(domain_by_id[dst_comp["domain"]].get("safety_isolated"))
            # Non-isolated/logic components may reach safety-isolated components ONLY for MCU1->DOM-ACT non_safety_cmd
            # or KCMD1/KCMD2->KSAFE1/KWALK1 start_inhibit.
            allowed_cross_domain = (
                (
                    n["from_id"] == "MCU1"
                    and dst_comp["domain"] == "DOM-ACT"
                    and dst_comp["safety_role"] == "actuator"
                    and n["signal_type"] == "non_safety_cmd"
                )
                or (
                    n["from_id"] in {"KCMD1", "KCMD2"}
                    and n["to_id"] in {"KSAFE1", "KWALK1"}
                    and n["signal_type"] == "start_inhibit"
                )
            )
            if (src_role == "logic_non_safety" or src_non_isolated) and dst_isolated and not allowed_cross_domain:
                raise SchemaValidationError(
                    f"{src}: net {n['net_id']!r} illegally links non-safety logic to hardware_cutoff"
                )
            if src_role == "power_source" and dst_comp["domain"] == "DOM-ACT" and dst_comp["safety_role"] == "actuator":
                raise SchemaValidationError(
                    f"{src}: net {n['net_id']!r} bypasses hardware STO directly from power_source to {dst_comp['id']!r}"
                )
        for c in components:
            if c["domain"] == "DOM-ACT" and c["safety_role"] == "actuator":
                has_cutoff_feed = any(
                    n["to_id"] == c["id"]
                    and n["signal_type"] == "switched_actuator"
                    and comp_by_id[n["from_id"]]["safety_role"] == "hardware_cutoff"
                    for n in nets
                )
                if not has_cutoff_feed:
                    raise SchemaValidationError(
                        f"{src}: DOM-ACT actuator {c['id']!r} lacks upstream hardware_cutoff switched_actuator feed"
                    )
        _validate_relays(
            src,
            comp_by_id,
            nets,
            washes=expected_machine_id in RULES,
            is_commercial="commercial" in str(profile["mechanics"]["power_class"]).lower(),
            fmea=payload.get("single_fault_fmea") or [],
            domain_by_id=domain_by_id,
        )

    fmea = payload.get("single_fault_fmea", [])
    if len(fmea) < 5:
        raise SchemaValidationError(f"{src}: single_fault_fmea requires >= 5 scenarios")
    for row in fmea:
        if row.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: FMEA {row['fault_id']!r} must be 'unmeasured'")
        for cid in row["affected_components"]:
            if cid not in comp_ids:
                raise SchemaValidationError(f"{src}: FMEA {row['fault_id']!r} unknown component {cid!r}")
        text = f"{row['scenario']} {row['hardware_mitigation']}"
        undrawn, unnamed = set(PART_ID.findall(text)) - comp_ids, UNNAMED_PART.search(text)
        if undrawn or unnamed:
            problem = f"counts on {sorted(undrawn)}, which no diagram has" if undrawn else f"must name the {unnamed[0]!r} part by its ID"
            raise SchemaValidationError(f"{src}: FMEA {row['fault_id']!r} {problem}")

    ctp = payload.get("ctp_traceability", [])
    if len(ctp) != 6:
        raise SchemaValidationError(f"{src}: ctp_traceability must contain CTP-01..CTP-06")
    for row in ctp:
        if row.get("hardware_status") != "unmeasured" or row.get("bench_measurements") != []:
            raise SchemaValidationError(f"{src}: CTP {row['test_id']!r} must remain unmeasured")
        for cid in row["verified_components"]:
            if cid not in comp_ids:
                raise SchemaValidationError(f"{src}: CTP {row['test_id']!r} unknown component {cid!r}")

    return payload


def check_parts_listed(netlist: dict[str, Any], bom: dict[str, Any]) -> None:
    """Every part in a diagram needs a row on the parts list. Electrical parts share no row with mechanical ones."""
    src = f"machines/{netlist['machine_id']}/sub-bom.json"
    drawn = {c["id"]: c for c in netlist["components"]}
    electrical = {part: row["rating"] for row in bom["electrical_parts"] for part in row["ids"]}
    cad_parts = [part for group in bom["groups"].values() for part in group["parts"]]
    mechanical = {part for row in [*cad_parts, *bom["cots_fastener_schedule"]] for part in row.get("ids", [])}
    listed = electrical.keys() | mechanical
    for parts, problem in (
        (drawn.keys() - listed, "does not list"),
        ({part for part in listed - drawn.keys() if not HARNESS_ONLY_PART.fullmatch(part)}, "lists parts no diagram has,"),
        (electrical.keys() & mechanical, "lists as both electrical and mechanical"),
    ):
        if parts:
            raise SchemaValidationError(f"{src} {problem} {sorted(parts)}")
    # These limits are part of the safety case, so the part to buy must promise them.
    waits = "KSAFE1" in drawn and f"{RESTART_DWELL_MS} ms" in drawn["KSAFE1"]["spec"]
    for part, limit, value in (
        ("KSAFE1", "start_delay_ms", RESTART_DWELL_MS if waits else None),
        ("TFUSE1", "trip_c", THERMAL_CUTOFF_LIMIT_C),
        ("SPR_BRK", "grip_ms", BRAKE_GRIP_MS),
    ):
        if part in electrical and electrical[part].get(limit) != value:
            raise SchemaValidationError(f"{src}: {part} needs {limit} {value}, not {electrical[part].get(limit)}")


def _word_truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0]
    return (cut if cut else text[: max_len - 1]) + "…"


def render_safety_schematic_svg(netlist: dict[str, Any]) -> str:
    """Render a clean vector SVG hardware safety architecture schematic (stdlib-only).

    Uses 3-line component boxes (248x56 px) to prevent text overflow, a separate
    port and lane for every net, and a top SVG pill-label layer drawn after
    component boxes so no net label is occluded.
    """
    domains = netlist["power_domains"]
    components = netlist["components"]
    nets = netlist["nets"]

    by_dom: dict[str, list[dict[str, Any]]] = {d["domain_id"]: [] for d in domains}
    for c in components:
        by_dom[c["domain"]].append(c)

    top_margin = 84.0
    dense_nets = len(nets) >= 30
    band_h = 136.0 if dense_nets else 124.0
    usable_h = max(560.0, band_h * len(domains))
    bottom_extra = 42.0 if dense_nets else 0.0
    # Nets that skip a row run down the right edge, 10 px apart. Widen the page when they would reach the boxes.
    row_of = {c["id"]: [d["domain_id"] for d in domains].index(c["domain"]) for c in components}
    skips = sum(abs(row_of[n["to_id"]] - row_of[n["from_id"]]) > 1 for n in nets)
    board_w = max(96 + 4 * 392, 96 + 281 * max(4, *(len(row) for row in by_dom.values())))
    width, height = max(board_w, board_w - 44 + 10 * skips), int(usable_h + bottom_extra) + 220
    row_h = usable_h / max(1, len(domains))
    box_w, box_h = 248.0, 56.0

    coords: dict[str, tuple[float, float]] = {}
    titles: list[str] = []
    dom_row_idx: dict[str, int] = {}
    dom_col_idx: dict[str, int] = {}
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        "<defs>",
        '  <marker id="arrow-sto" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#ef4444"/></marker>',
        '  <marker id="arrow-pwr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/></marker>',
        '  <marker id="arrow-act" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/></marker>',
        '  <marker id="arrow-mech" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e"/></marker>',
        '  <marker id="arrow-rst" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#c084fc"/></marker>',
        '  <marker id="arrow-cmd" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8"/></marker>',
        "</defs>",
        f'<rect width="{width}" height="{height}" fill="#0b1018"/>',
        f'<rect x="16" y="14" width="{width - 32}" height="56" rx="8" fill="#131c2a" stroke="#334155" stroke-width="1.5"/>',
        f'<text x="32" y="39" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="18" font-weight="700">{html.escape(netlist["display_name"])} — Hardware Safety Schematic</text>',
        f'<text x="32" y="59" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="11">Architecture: {html.escape(netlist["architecture_class"])}  |  Zero-Software Cutoff Path  |  Hardware Status: UNMEASURED</text>',
        f'<rect x="{width - 266}" y="24" width="234" height="34" rx="6" fill="#451a03" stroke="#f59e0b" stroke-width="1.2"/>',
        f'<text x="{width - 149}" y="46" text-anchor="middle" fill="#fde68a" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">SIMULATION ONLY · UNMEASURED</text>',
    ]

    for idx, d in enumerate(domains):
        y0 = top_margin + idx * row_h
        iso = bool(d["safety_isolated"])
        stroke = "#1e3a5f" if iso else "#475569"
        dash = "" if iso else ' stroke-dasharray="6 4"'
        band_rect_h = (row_h - 8.0) + (bottom_extra if idx == len(domains) - 1 else 0.0)
        svg.append(
            f'<rect x="16" y="{y0 + 3:.1f}" width="{width - 32}" height="{band_rect_h:.1f}" rx="8" fill="#101826" stroke="{stroke}" stroke-width="1.2"{dash}/>'
        )
        titles.append(
            f'<text x="28" y="{y0 + 19:.1f}" fill="#38bdf8" stroke="#101826" stroke-width="5" paint-order="stroke" font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" font-weight="700">{html.escape(d["domain_id"])}: {html.escape(d["name"])}</text>'
        )
        dom_comps = by_dom[d["domain_id"]]
        n_c = max(1, len(dom_comps))
        spacing = (board_w - 96.0) / n_c
        for j, c in enumerate(dom_comps):
            cx = 48.0 + spacing * (j + 0.5)
            cy = y0 + row_h * 0.5
            coords[c["id"]] = (cx, cy)
            dom_row_idx[c["id"]] = idx
            dom_col_idx[c["id"]] = j

    net_styles = {
        "safety_sto": ("#ef4444", "2.2", "", "url(#arrow-sto)"),
        "power_supply": ("#f59e0b", "2.0", "", "url(#arrow-pwr)"),
        "switched_actuator": ("#38bdf8", "2.0", "", "url(#arrow-act)"),
        "mechanical_link": ("#22c55e", "2.0", "", "url(#arrow-mech)"),
        "manual_reset": ("#c084fc", "2.0", "", "url(#arrow-rst)"),
        "non_safety_cmd": ("#94a3b8", "1.6", ' stroke-dasharray="5 4"', "url(#arrow-cmd)"),
        "start_inhibit": ("#94a3b8", "1.6", ' stroke-dasharray="2 4"', "url(#arrow-cmd)"),
        "status_signal": ("#94a3b8", "1.6", ' stroke-dasharray="1 3"', "url(#arrow-cmd)"),
    }

    # Each net between non-adjacent boxes gets its own port on both boxes and its own lane between rows.
    # A net that skips a row runs down a gutter on the right and needs a second lane where it arrives.
    ports: dict[tuple[str, int], list[tuple[float, int]]] = {}
    lanes: dict[int, list[tuple[int, str]]] = {}
    gutters: dict[int, float] = {}
    pair_counts: dict[tuple[str, str], int] = {}
    for n in nets:
        pair = (n["from_id"], n["to_id"]) if n["from_id"] <= n["to_id"] else (n["to_id"], n["from_id"])
        pair_counts[pair] = pair_counts.get(pair, 0) + 1
    for n_idx, n in enumerate(nets):
        fid, tid = n["from_id"], n["to_id"]
        r1, r2 = dom_row_idx[fid], dom_row_idx[tid]
        pw = max(68.0, len(n["label"]) * 6.0 + 12.0)
        pair = (fid, tid) if fid <= tid else (tid, fid)
        if (
            pair_counts[pair] == 1
            and r1 == r2
            and abs(dom_col_idx[tid] - dom_col_idx[fid]) == 1
            and abs(coords[tid][0] - coords[fid][0]) - box_w >= pw + 8.0
        ):
            continue
        out_side = 1 if r2 >= r1 else -1  # 1 leaves through the bottom edge, -1 through the top.
        in_side = -1 if r2 > r1 else 1
        lanes.setdefault(r1 if out_side == 1 else r1 - 1, []).append((n_idx, "out"))
        x_out, x_in = coords[tid][0], coords[fid][0]
        if abs(r2 - r1) > 1:
            gutters[n_idx] = x_out = x_in = width - 22.0 - 10.0 * len(gutters)
            lanes.setdefault(r2 if in_side == 1 else r2 - 1, []).append((n_idx, "in"))
        ports.setdefault((fid, out_side), []).append((x_out, n_idx))
        ports.setdefault((tid, in_side), []).append((x_in, n_idx))
    port_xy: dict[tuple[str, int], tuple[float, float]] = {}
    for (cid, side), users in ports.items():
        for k, (_other_x, n_idx) in enumerate(sorted(users)):
            port_xy[cid, n_idx] = (coords[cid][0] + (k - (len(users) - 1) / 2) * 24.0, coords[cid][1] + side * box_h / 2)
    lane_ys: dict[tuple[int, str], float] = {}
    lane_spread = 42.0 if dense_nets else 30.0
    for gap, runs in lanes.items():
        runs.sort(key=lambda run: dom_row_idx[nets[run[0]]["from_id"]] > gap)  # Lines from above take the upper lanes.
        pitch = min(8.0, lane_spread / max(1, len(runs) - 1))
        center_offset = -2.0 if (dense_nets and gap == len(domains) - 1) else (-12.0 if dense_nets else -9.0)
        for k, run in enumerate(runs):
            lane_ys[run] = top_margin + (gap + 1) * row_h + center_offset + (k - (len(runs) - 1) / 2) * pitch

    # Lines that leave one box run side by side, so their labels aim for different parts of the run.
    leaving: dict[str, list[float]] = {}
    for n_idx, end in lane_ys:
        if end == "out":
            leaving.setdefault(nets[n_idx]["from_id"], []).append(port_xy[nets[n_idx]["from_id"], n_idx][0])
    # The straight runs each label may sit on, best first, then its text, color and net.
    # A run is both its ends, the spot to aim for and the label's height.
    net_labels: list[tuple[list[tuple[float, float, float, float]], str, str, str]] = []
    for n_idx, n in enumerate(nets):
        fid, tid = n["from_id"], n["to_id"]
        col, sw, dash, marker = net_styles.get(n["signal_type"], ("#94a3b8", "1.8", "", "url(#arrow-cmd)"))
        if (n_idx, "out") not in lane_ys:
            (x1, y1), (x2, _y2) = coords[fid], coords[tid]
            side = 1 if x2 > x1 else -1
            sx, ex = x1 + side * box_w / 2, x2 - side * box_w / 2
            points = [(sx, y1), (ex, y1)]
            middle = (sx + ex) / 2
            net_labels.append(([(middle, middle, middle, y1 - 12.0)], n["label"], col, n["net_id"]))
        else:
            (sx, sy), (ex, ey) = port_xy[fid, n_idx], port_xy[tid, n_idx]
            lane_y = lane_ys[n_idx, "out"]
            turn_x = gutters.get(n_idx, ex)
            points = [(sx, sy), (sx, lane_y), (turn_x, lane_y)]
            share = (sorted(leaving[fid]).index(sx) + 0.5) / len(leaving[fid])
            lo, hi = sorted((sx, turn_x))
            runs = [(lo, hi, lo + share * (hi - lo), lane_y + 2.5)]
            if n_idx in gutters:
                arrive_y = lane_ys[n_idx, "in"]
                points += [(turn_x, arrive_y), (ex, arrive_y)]
                runs.append((ex, turn_x, (ex + turn_x) / 2, arrive_y + 2.5))
            points.append((ex, ey))
            net_labels.append((runs, n["label"], col, n["net_id"]))
        path = " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
        svg.append(f'<path data-net="{html.escape(n["net_id"], quote=True)}" d="M {path}" fill="none" stroke="{col}" stroke-width="{sw}"{dash} marker-end="{marker}"/>')
    svg.extend(titles)

    # Component blocks (drawn above wire channels, 3 crisp non-overflowing lines)
    for c in components:
        cx, cy = coords[c["id"]]
        fill, stroke = ROLE_COLORS[c["safety_role"]]
        role_text_col = ROLE_TEXT_COLORS.get(c["safety_role"], stroke)
        dash = ' stroke-dasharray="4 3"' if c["safety_role"] == "logic_non_safety" else ""
        short_lbl = _word_truncate(str(c["label"]), 30)
        svg.append(
            f'<rect data-role="comp-box" x="{cx - box_w/2:.1f}" y="{cy - box_h/2:.1f}" width="{box_w}" height="{box_h}" rx="7" fill="{fill}" stroke="{stroke}" stroke-width="1.8"{dash}/>'
        )
        svg.append(
            f'<text x="{cx:.1f}" y="{cy - 13:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10" font-weight="700">{html.escape(c["id"])}</text>'
        )
        svg.append(
            f'<text x="{cx:.1f}" y="{cy + 3:.1f}" text-anchor="middle" data-role="comp-label" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" font-weight="700">{html.escape(short_lbl)}</text>'
        )
        svg.append(
            f'<text x="{cx:.1f}" y="{cy + 19:.1f}" text-anchor="middle" fill="{role_text_col}" font-family="ui-monospace,monospace" font-size="9">{html.escape(c["safety_role"].upper())}</text>'
        )

    # Top layer: one label per net, on its own line. The shortest lines have the least room, so they go first.
    comp_boxes = [(cx - box_w / 2, cy - box_h / 2, cx + box_w / 2, cy + box_h / 2) for cx, cy in coords.values()]
    placed: list[tuple[float, float, float, float]] = []
    for runs, label, col, net_id in sorted(net_labels, key=lambda item: item[0][0][1] - item[0][0][0]):
        pw = max(68.0, len(label) * 6.0 + 12.0)
        clear: list[tuple[float, float]] = []
        for lo, hi, target, y in runs:
            lo, hi = lo + pw / 2, hi - pw / 2
            if lo > hi:  # The line is shorter than its label.
                lo = hi = (lo + hi) / 2
            target = min(max(target, lo), hi)
            spots = sorted((lo + 4.0 * k for k in range(int((hi - lo) / 4.0) + 1)), key=lambda x: abs(x - target))
            clear += [
                (x, y) for x in spots
                if not any(x - pw / 2 < x1 + 3 and x + pw / 2 > x0 - 3 and y - 10 < y1 + 1 and y + 5 > y0 - 1 for x0, y0, x1, y1 in placed)
                and not any(x - pw / 2 < x1 + 1 and x + pw / 2 > x0 - 1 and y - 10 < y1 + 1 and y + 5 > y0 - 1 for x0, y0, x1, y1 in comp_boxes)
            ]
        x, y = clear[0] if clear else (runs[0][2], runs[0][3])
        placed.append((x - pw / 2, y - 10, x + pw / 2, y + 5))
        svg.append(
            f'<rect data-role="net-pill" data-net="{html.escape(net_id, quote=True)}" x="{x - pw / 2:.1f}" y="{y - 10:.1f}" width="{pw:.1f}" height="15" rx="4" fill="#0b1018" fill-opacity="0.94" stroke="{col}" stroke-width="0.8"/>'
        )
        svg.append(
            f'<text x="{x:.1f}" y="{y + 1:.1f}" text-anchor="middle" fill="{col}" font-family="ui-monospace,monospace" font-size="9.5">{html.escape(label)}</text>'
        )

    # Legend & FMEA summary footer
    fy = top_margin + usable_h + bottom_extra + 14.0
    svg.append(
        f'<rect x="16" y="{fy:.1f}" width="{width - 32}" height="106" rx="8" fill="#131c2a" stroke="#334155" stroke-width="1.2"/>'
    )
    svg.append(
        f'<text x="30" y="{fy + 22:.1f}" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">Single-Fault FMEA Coverage ({len(netlist["single_fault_fmea"])} Scenarios) &amp; Legend</text>'
    )
    legend = [
        ("Power Source", "#f59e0b"),
        ("Hardware STO Cutoff", "#ef4444"),
        ("Manual Reset", "#c084fc"),
        ("Passive Mechanical", "#22c55e"),
        ("Switched Actuator", "#38bdf8"),
        ("Non-Safety Logic", "#94a3b8"),
    ]
    lx = 30
    for lbl, col in legend:
        svg.append(f'<rect x="{lx}" y="{fy + 34:.1f}" width="12" height="12" rx="2" fill="{col}"/>')
        svg.append(f'<text x="{lx + 18}" y="{fy + 44:.1f}" fill="#cbd5e1" font-family="ui-sans-serif,system-ui,sans-serif" font-size="11">{lbl}</text>')
        lx += 185

    fmea_brief = " | ".join(
        f"{r['fault_id']}: {_word_truncate(r['scenario'], 38)}"
        for r in netlist["single_fault_fmea"][:3]
    )
    svg.append(
        f'<text x="30" y="{fy + 70:.1f}" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="10">{html.escape(fmea_brief)}</text>'
    )
    svg.append(
        f'<text x="30" y="{fy + 92:.1f}" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | veterinary_or_animal_tested=false | CTP-01..CTP-06: UNMEASURED</text>'
    )
    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    return xml_text


def _buying_section(boms: dict[str, dict[str, Any]]) -> list[str]:
    """What to check before buying the relays, the belt brake, the main fuse and the cutoff, with ratings from the parts lists."""
    rated = {
        mid.upper(): {part: row["rating"] for row in boms[mid]["electrical_parts"] for part in row["ids"]}
        for mid in ("d01", "d02", "d03", "d04", "d06")
    }
    estop = {code: max(parts["KEST1"]["contacts_a"].values()) for code, parts in rated.items()}
    safety = max(amps for parts in rated.values() for amps in parts["KSAFE1"]["contacts_a"].values())
    # The PNOZ s10 carries 12 A, and allows a slow fuse of up to 10 A.
    weak_list = [code for code, amps in estop.items() if amps > 12.0]
    weak = ", ".join(weak_list[:-1]) + f" and {weak_list[-1]}" if len(weak_list) > 1 else weak_list[0]
    *others, last = [code for code, parts in rated.items() if parts["F2"]["fuse_a"]["F2"] > 10.0]
    return [
        "## 4. Buying the Electrical Parts",
        "",
        "Each `sub-bom.json` lists every electrical part in the wiring diagram and harness, under the same name. The D01–D04 and D06 build "
        "manuals print that list with the rating each part needs. A check fails if a rating stops matching the wire harness, "
        "the start delay, the cutoff temperature or the brake's grip time.",
        "",
        "Seven parts are easy to get wrong:",
        "",
        f"- **Relay contacts.** Each must carry 1.25 times its circuit's current. That is `{min(estop.values()):g}` to "
        f"`{max(estop.values()):g} A` for `KEST1` (with separate `48 V` and `24 V` poles on D06) and up to `{safety:g} A` for `KSAFE1`. Each safety relay on D01–D04 and D06 also needs both "
        "a `Y32` status output and a separate NC auxiliary contact (`41-42`, or `51-52` on a 4-NO relay such as D02/D06 `KSAFE1` and D06 `KEST1`) so `MCU1` reads a "
        "complementary pair, and D06's `RST1` needs two isolated NO contact blocks (`2 NO`) so `KEST1` and `KSAFE1` reset loops never cross-couple. Common safety relays carry less current than the heater circuits need. A Pilz "
        "PNOZ s4 is rated for [6 A per contact](https://www.pilz.com/download/open/PNOZ_s4_Operat_Man_21396-EN-16.pdf) (it does include "
        "both `Y32` and `41-42`). The "
        "[PNOZ s10 contact block](https://www.pilz.com/download/open/PNOZ_s10_Operat_Man_21402-EN-16.pdf) carries 12 A (with 4 NO + 1 NC "
        f"aux `51-52`), which is still too little for `KEST1` on {weak} (and `KSAFE1` on D06 needs `{max(rated['D06']['KSAFE1']['contacts_a'].values()):g} A` on `MAC_P`/`UVC_H`). "
        f"For motors and other inductive loads its limit drops to 7.5 A; on D06, the `13-14` conveyor poles on `KEST1`, `KSAFE1`, and `KWALK1` must switch `{rated['D06']['KEST1']['contacts_a']['13-14']:g} A` inductive motor current at `48 V DC` (where `24 V DC` contact ratings do not transfer directly). The "
        f"belt brake gives D02's and D06's `KSAFE1` a fourth NO contact (and separate `48 V`/`24 V` poles also require a fourth NO contact on D06's `KEST1`), whereas a PNOZ s4 has three. A "
        "[PNOZ s7 expansion](https://www.pilz.com/download/open/PNOZ_s7_Operat_Man_21399-EN-10.pdf) adds four, but they can take "
        f"30 ms to open, and this design allows `{STO_DROP_LIMIT_MS} ms`.",
        "- **Command-off relays (`KCMD1`, `KCMD2`).** Both sit in series in every load relay's start loop and must be independent "
        "IEC 61810-3 Class A force-guided relays (such as the Omron G7SA-2A2B, 24 V DC coil ~15 mA, 2 NO + 2 NC forcibly guided) "
        "driven by separate diode-OR feeds from `MCU1`, with one forcibly-guided NO contact (`33-34`) on each wired back to `MCU1` "
        "for runtime EDM weld detection so no single welded NC contact, broken diode-OR wire, or stuck driver goes unnoticed.",
        "- **D03 fold switch (`STOW1`).** Needs **3 NC + 1 NO** slow-action positive-opening contacts (2 NC for dual-channel STO, plus "
        "complementary `AUX_NC` + `AUX_NO` for `MCU1`). Compact 3-pole bodies like the Omron D4N stop at 2 NC + 1 NO; a 4-pole safety "
        "interlock switching element (such as Euchner `3131H`, 3 NC + 1 NO) or two mechanically linked switches is needed.",
        f"- **Belt brake.** `SPR_BRK` (`8 N·m` on D02, `16 N·m` on D06) must grip within `{BRAKE_GRIP_MS} ms` of losing power. The 8 N·m "
        "[INTORQ BFK458](https://www.kendrion.com/fileadmin/user_upload/Downloads/Datasheets_Operating_instructions/Industrial_Brakes_INTORQ/operating-instructions-spring-applied-brake-BFK458.pdf) "
        "averages that with a 205 V coil, when a contact on its DC side cuts the power. Both D02's and D06's coils are 24 V (and a larger 16 N·m brake can grip slower), so ask the maker for "
        "that figure, and expect some brakes to be slower. The "
        "[D02 engineering pack](D02_BENCH_PROTOTYPE.md) gives the slowest brake that still stops in time. Put a varistor across the coil. "
        "With a plain diode instead, a brake can take [6 to 10 times longer](https://mayr.com.sg/wp-content/uploads/2025/03/IO_b.8.8.en_.pdf).",
        "- **Main fuse.** The harness gives `F2` (and D06's `48 V DC` main fuse `F11`, `10 A`) a size but not a type. The PNOZ s10 allows a quick-acting fuse of up to 16 A "
        f"ahead of its contacts, but a slow one of only 10 A. A slow `F2` would be too big on {', '.join(others)} and {last}, and `F11` also requires DC-rated fuse-type coordination for `48 V DC`.",
        "- **Thermal cutoff.** The simulated controller turns the heater off at 36 °C. `TFUSE1` must open by "
        f"`{THERMAL_CUTOFF_LIMIT_C} °C` and stay open until someone resets it. That means a manual-reset part set to 38 °C and "
        "accurate to 2 °C. The [KSD301](http://www.mantech.co.za/Datasheets/Products/KSD301-H31-SERIES.pdf) and "
        "[AT-T24](https://www.alpha-therm.com/wp-content/uploads/2023/02/AT-T24-Series.pdf) datasheets offer 3 °C at best, but "
        f"the AT-T24's maker takes custom orders. The AT-T24 was lab-tested at 10 A and 24 V DC (D06 needs {rated['D06']['TFUSE1']['min_a']:g} A or a pilot-duty safety contactor). The KSD301 datasheet lists no DC rating.",
        f"- **Start delay.** `KSAFE1` on D01–D04 must wait at least `{RESTART_DWELL_MS} ms`. A timer can close before its setting, so set it "
        "longer. If a part inside it fails, a [PNOZ s9](https://www.pilz.com/download/open/PNOZ_s9_Operat_Man_21401-EN-16.pdf) "
        "can close 15% plus 20 ms early. Its 1 s setting then guarantees only 0.83 s, and its 1.5 s setting 1.25 s.",
        "",
        "These figures come from the makers' datasheets. No part has been bought or tested.",
    ]


def render_safety_and_sub_bom_markdown(
    netlists: dict[str, dict[str, Any]],
    boms: dict[str, dict[str, Any]],
) -> str:
    lines = [
        "# Hardware Safety Schematics, Single-Fault FMEAs & Reconciled Sub-BOMs (`D01`–`D06`)",
        "",
        "> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All wiring netlists, mechanical interlock diagrams, single-fault FMEAs, sub-BOM masses, and `CTP-01`–`CTP-06` bench-test protocols remain **analytical concepts pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `veterinary_or_animal_tested: false`, `hardware_status: \"unmeasured\"`, `bench_measurements: []`).",
        "",
        "## 1. Cross-Catalog Safety & Sub-BOM Summary",
        "",
        "| ID | Safety Architecture | Reconciled Mass | CAD Parts | Unmodeled Fasteners (`cad_modeled: false`) | Electrical Parts | FMEA Cases | Hardware Schematic |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    for mid in EXPECTED_MACHINE_IDS:
        nl = netlists[mid]
        bom = boms[mid]
        tot = bom["cad_bom_totals"]
        lines.append(
            f"| **{nl['code']}** | `{nl['architecture_class']}` | `{tot['total_estimated_mass_kg']:.1f} kg` (Δ `{tot['mass_delta_kg']:+.2f}`) | "
            f"`{tot['part_count']}` | `{len(bom['cots_fastener_schedule'])}` schedules | "
            f"`{len(bom['electrical_parts'])}` rows | `{len(nl['single_fault_fmea'])}` | "
            f"[SVG](schematics/{mid}_safety_schematic.svg) / [`safety-wiring.json`](../machines/{mid}/safety-wiring.json) |"
        )

    lines.extend(
        [
            "",
            "## 2. Flagship Contrast: `D02` Hardware-STO vs. `D05` Zero-Electronics Mechanical Interlock",
            "",
            "### `D02` Under-Deck Washdown Belt (Automated Tier B Flagship)",
            "![D02 Safety Schematic](schematics/d02_safety_schematic.svg)",
            "",
            "### `D05` Zero-Electronics Passive Gravity-Slat Unit (0 W Track 2 Champion)",
            "![D05 Safety Schematic](schematics/d05_safety_schematic.svg)",
            "",
            "## 3. What Opens and Closes Each Relay",
            "",
            "A relay that feeds a load never closes while an actuator command is on, so every restart needs a new command.",
            "",
            "| Relay | Machines | Feeds | Opens when | Closes when |",
            "|---|---|---|---|---|",
            "| `KEST1` | D01–D04, D06 | `KSAFE1` and `KWALK1` | The E-stop, apron, portal bar or pull cord trips, or mains power fails | `RST1` is pressed and let go |",
            "| `KSAFE1` | D01–D04, D06 | Every actuator | A dog is detected, `KEST1` opens, the walk key goes in, or the D03 deck unlatches | "
            "Every command is off and every input is healthy. D01–D04 also wait until the inputs have stayed healthy for "
            f"`{RESTART_DWELL_MS} ms`. D06 waits for a second press of `RST1` |",
            "| `KWALK1` | D02, D06 | Only the walking belt | The walk key is pulled, or `KEST1` opens | The walk key is in and every command is off |",
            "",
            "`MCU1` has a separate command for every actuator. Two independent IEC 61810-3 force-guided relays, `KCMD1` and "
            "`KCMD2`, each sense every command via separate diode-OR feeds and wire their NC contacts in series in the `KSAFE1` "
            "and `KWALK1` start loops. Neither can close a relay or hold one closed, and if one welds shut the other still blocks "
            "a restart while the welded relay's mechanically linked NO EDM contact (`33-34`) fails to close and causes `MCU1` to "
            f"latch `LED1` and cut every command within `{SKEW_MS} ms`. Every command is a steady signal, because a relay could miss a pulsed one.",
            "",
            "On D01–D04 and D06, `MCU1` reads a complementary NO/NC status pair from each relay (`Y32` plus the isolated NC aux contact) "
            "and from D03's `STOW1` (`AUX_NC` plus `AUX_NO`), which is how it knows when to wash and detects any broken or "
            "shorted-to-24 V status wire. It cannot switch a relay. [The simulation report](SAFETY_HIL_VERIFICATION.md#what-starts-a-wash) "
            "says what it waits for.",
            "",
            *_buying_section(boms),
            "",
            "## 5. Canine Test Protocol Traceability (`CTP-01`–`CTP-06` — All `unmeasured`)",
            "",
            "| Test ID | Protocol Focus | Hardware Status |",
            "|---|---|---|",
            "| **CTP-01** | Occupancy Interlock Zero-Motion Proof (STO relay / mechanical weight latch) | `unmeasured` |",
            "| **CTP-02** | Paw/Tail Pinch & Slat-Gap (`<= 3.5 mm`) Probe Clearance | `unmeasured` |",
            "| **CTP-03** | Mains Power-Loss Safe-Stop / Torsion-Spring Fail-Closed Proof | `unmeasured` |",
            "| **CTP-04** | `40 °C` Mechanical Thermal Cutoff & Splash/Liquid Containment Proof | `unmeasured` |",
            "| **CTP-05** | Negative-Pressure Carbon Airflow / Passive Siphon Odor Seal Proof | `unmeasured` |",
            "| **CTP-06** | `1.5×` Max Dog Load Tip/Slide & Wall-Anchor Structural Proof | `unmeasured` |",
            "",
            "## 6. Verification Commands",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.sub_bom --check",
            "PYTHONPATH=src python3 -m dog_machines.safety_wiring --check",
            "```",
            "",
        ]
    )
    text = "\n".join(lines)
    validate_no_host_paths(text, "docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md")
    validate_no_currency(text, "docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md")
    return text


def write_all_safety_wiring(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    boms = validate_all_sub_boms(root)
    out: dict[str, dict[str, Any]] = {}
    svg_dir = root / "docs" / "schematics"
    svg_dir.mkdir(parents=True, exist_ok=True)
    for mid in EXPECTED_MACHINE_IDS:
        nl = build_safety_wiring(mid, profiles[mid])
        check_parts_listed(nl, boms[mid])
        write_json_clean(root / "machines" / mid / "safety-wiring.json", nl)
        (svg_dir / f"{mid}_safety_schematic.svg").write_text(
            render_safety_schematic_svg(nl), encoding="utf-8"
        )
        out[mid] = nl
    (root / "docs" / "SAFETY_SCHEMATICS_AND_SUB_BOMS.md").write_text(
        render_safety_and_sub_bom_markdown(out, boms), encoding="utf-8"
    )
    return out


def validate_all_safety_wiring(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    boms = validate_all_sub_boms(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in EXPECTED_MACHINE_IDS:
        json_p = root / "machines" / mid / "safety-wiring.json"
        svg_p = root / "docs" / "schematics" / f"{mid}_safety_schematic.svg"
        if not json_p.exists():
            raise SchemaValidationError(f"Missing machines/{mid}/safety-wiring.json")
        if not svg_p.exists():
            raise SchemaValidationError(f"Missing docs/schematics/{mid}_safety_schematic.svg")
        expected = build_safety_wiring(mid, profiles[mid])
        actual = validate_safety_wiring(loads_strict_json(json_p), mid, profiles[mid])
        if actual != expected:
            raise SchemaValidationError(f"machines/{mid}/safety-wiring.json out of sync")
        check_parts_listed(actual, boms[mid])
        expected_svg = render_safety_schematic_svg(actual)
        actual_svg = svg_p.read_text(encoding="utf-8")
        ET.fromstring(actual_svg)
        if actual_svg != expected_svg:
            raise SchemaValidationError(f"docs/schematics/{mid}_safety_schematic.svg out of sync")
        out[mid] = actual

    md_p = root / "docs" / "SAFETY_SCHEMATICS_AND_SUB_BOMS.md"
    if not md_p.exists():
        raise SchemaValidationError("Missing docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md")
    if md_p.read_text(encoding="utf-8") != render_safety_and_sub_bom_markdown(out, boms):
        raise SchemaValidationError("docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md out of sync")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify D01-D06 hardware safety schematics.")
    parser.add_argument("--check", action="store_true", help="Verify tracked netlists, SVGs & docs parity.")
    args = parser.parse_args(argv)
    if args.check:
        nls = validate_all_safety_wiring()
        print(f"Safety wiring & SVG schematics parity PASS ({len(nls)}/6 machines, all hardware unmeasured)")
    else:
        nls = write_all_safety_wiring()
        print(f"Generated {len(nls)} safety-wiring.json, 6 vector SVG schematics, and docs/SAFETY_SCHEMATICS_AND_SUB_BOMS.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
