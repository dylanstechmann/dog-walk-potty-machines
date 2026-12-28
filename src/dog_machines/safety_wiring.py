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
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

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

SAFETY_WIRING_SCHEMA = "dog-walk-potty-machines/safety-wiring-netlist/1"

# Targets shared by the powered netlists and the commercial tunnel simulation.
STO_DROP_LIMIT_MS = 25
THERMAL_CUTOFF_LIMIT_C = 40
OCCUPANCY_TEST_KG = 5
# How long every KSAFE1 input must stay healthy before D01-D04 re-energize. A dog that hops
# 0.30 m leaves the pad for 2 * sqrt(2h / g) = 0.49 s, so 1 s allows twice that. Assumed, not measured.
RESTART_DWELL_MS = 1000

VALID_SAFETY_ROLES: tuple[str, ...] = (
    "power_source",
    "hardware_cutoff",
    "passive_mechanical",
    "actuator",
    "logic_non_safety",
    "test_point",
)

ROLE_COLORS: dict[str, tuple[str, str]] = {
    "power_source": ("#422a0d", "#f59e0b"),
    "hardware_cutoff": ("#451219", "#ef4444"),
    "passive_mechanical": ("#0f3526", "#22c55e"),
    "actuator": ("#132a44", "#38bdf8"),
    "logic_non_safety": ("#242933", "#94a3b8"),
    "test_point": ("#2d1f47", "#c084fc"),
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
    estop_without_reset: bool = False,
) -> dict[str, Any]:
    code = profile["code"]
    is_commercial = "commercial" in str(profile["mechanics"]["power_class"]).lower()
    # The D06 simulation latches each trip until the run ends, so only D01-D04 carry a restart dwell.
    sto_targets = f"<= {STO_DROP_LIMIT_MS} ms target, unmeasured"
    relay_restart = ctp01_restart = ""
    if not is_commercial:
        sto_targets = f"<= {STO_DROP_LIMIT_MS} ms drop and >= {RESTART_DWELL_MS} ms restart dwell targets, unmeasured"
        relay_restart = f"; start delay holds it open until every input has stayed healthy for {RESTART_DWELL_MS} ms"
        ctp01_restart = f", and stays at 0 V until the pad has been clear for >= {RESTART_DWELL_MS} ms"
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

    components: list[dict[str, Any]] = [
        {"id": "PSU1", "label": psu_label, "domain": "DOM-SUPPLY", "safety_role": "power_source", "spec": supply_spec, "hardware_status": "unmeasured"},
        {"id": "OCC1", "label": "Dual-NC Occupancy Pad", "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": occupancy_spec, "hardware_status": "unmeasured"},
        {"id": extra_interlock[0], "label": extra_interlock[1], "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": extra_interlock[2], "hardware_status": "unmeasured"},
        {"id": "KSAFE1", "label": "Force-Guided STO Relay", "domain": "DOM-STO", "safety_role": "hardware_cutoff", "spec": f"Dual-channel redundant NO contactors cutting actuator bus independently of MCU{relay_restart}", "hardware_status": "unmeasured"},
        {"id": "TFUSE1", "label": "40 C Thermal Cutoff", "domain": "DOM-ACT", "safety_role": "hardware_cutoff", "spec": "Series mechanical bimetallic snap-action fuse on rinse heater", "hardware_status": "unmeasured"},
    ]
    for aid, alabel, aspec in actuators:
        components.append(
            {"id": aid, "label": alabel, "domain": "DOM-ACT", "safety_role": "actuator", "spec": aspec, "hardware_status": "unmeasured"}
        )
    components.extend(
        [
            {"id": "FAN1", "label": "Carbon Plenum Blower", "domain": "DOM-PASSIVE", "safety_role": "actuator", "spec": odor_blower_spec, "hardware_status": "unmeasured"},
            {"id": passive_element[0], "label": passive_element[1], "domain": "DOM-PASSIVE", "safety_role": "passive_mechanical", "spec": passive_element[2], "hardware_status": "unmeasured"},
            {"id": "MCU1", "label": "Non-Safety Cycle MCU", "domain": "DOM-LOGIC", "safety_role": "logic_non_safety", "spec": "Phase sequencing & telemetry only; zero override authority over KSAFE1", "hardware_status": "unmeasured"},
        ]
    )

    nets: list[dict[str, Any]] = [
        {"net_id": f"NET-{code}-PWR", "from_id": "PSU1", "to_id": "KSAFE1", "signal_type": "power_supply", "label": "Isolated DC Bus"},
        {"net_id": f"NET-{code}-OCC", "from_id": "OCC1", "to_id": "KSAFE1", "signal_type": "safety_sto", "label": "Dual-NC Occupied Cut"},
        {"net_id": f"NET-{code}-INT2", "from_id": extra_interlock[0], "to_id": "KSAFE1", "signal_type": "safety_sto", "label": "Series Hardware Trip"},
        {"net_id": f"NET-{code}-THERM", "from_id": "KSAFE1", "to_id": "TFUSE1", "signal_type": "safety_sto", "label": "Switched Wash Rail"},
        {"net_id": f"NET-{code}-FAN", "from_id": "PSU1", "to_id": "FAN1", "signal_type": "power_supply", "label": "Dedicated Odor Rail"},
        {"net_id": f"NET-{code}-PASS", "from_id": passive_link_from, "to_id": passive_element[0], "signal_type": "mechanical_link", "label": passive_link_label},
        {"net_id": f"NET-{code}-CMD", "from_id": "MCU1", "to_id": actuators[0][0], "signal_type": "non_safety_cmd", "label": "Non-Safety Enable"},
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
            "hardware_mitigation": "Dual-NC occupancy switches open KSAFE1 coil upstream of actuators; zero software path can energize scraper, gate, or wash manifold.",
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-02",
            "scenario": "Paw or tail approaches belt/roller pinch boundary",
            "affected_components": [extra_interlock[0], "KSAFE1", actuators[0][0]],
            "hardware_mitigation": f"Covered roller aprons + <= {profile['mechanics']['slat_gap_mm']} mm slat gap + hardware trip ({extra_interlock[1]}) opens KSAFE1 immediately.",
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-03",
            "scenario": mains_loss_scenario,
            "affected_components": ["PSU1", "KSAFE1", passive_element[0]],
            "hardware_mitigation": f"KSAFE1 drops open passively; {passive_element[1]} engages mechanical safe state with zero stored downward crush hazard.",
            "residual_risk": "low_pending_bench_proof",
            "hardware_status": "unmeasured",
        },
        {
            "fault_id": f"FMEA-{code}-04",
            "scenario": "Rinse heater MOSFET shorts closed (over-temperature risk)",
            "affected_components": ["TFUSE1", actuators[-1][0]],
            "hardware_mitigation": "Series 40 C mechanical bimetallic cutoff opens heater power directly independent of MCU thermistor reading.",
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
    if not is_commercial:
        fmea.append(
            {
                "fault_id": f"FMEA-{code}-06",
                "scenario": "Pad contact bounces or the dog hops while an actuator command is stuck on",
                "affected_components": ["OCC1", "KSAFE1"],
                "hardware_mitigation": f"The first open contact commits the KSAFE1 drop. KSAFE1 re-closes only after {RESTART_DWELL_MS} ms with every input healthy, twice the airborne time of an assumed 0.30 m hop.",
                "residual_risk": "low_pending_bench_proof",
                "hardware_status": "unmeasured",
            }
        )
    if estop_without_reset:
        fmea.append(
            {
                "fault_id": f"FMEA-{code}-07",
                "scenario": "Latching E-stop is released while an actuator command is stuck on",
                "affected_components": [extra_interlock[0], "KSAFE1"],
                "hardware_mitigation": f"Open gap. The netlist has no reset input, so KSAFE1 re-closes {RESTART_DWELL_MS} ms after release. A powered build needs a monitored manual reset.",
                "residual_risk": "open_design_gap",
                "hardware_status": "unmeasured",
            }
        )

    ctp = [
        {"test_id": "CTP-01", "title": "Occupancy Interlock Zero-Motion Proof", "target_criteria": f"Wash/gate actuator rail reads 0 V within <= {STO_DROP_LIMIT_MS} ms under {OCCUPANCY_TEST_KG} kg dummy load while MCU commands wash{ctp01_restart}", "verified_components": ["OCC1", "KSAFE1"], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-02", "title": "Paw/Tail Pinch & Slat-Gap Gauge Proof", "target_criteria": f"<= {profile['mechanics']['slat_gap_mm']} mm slat gap gauge pass + covered roller apron probe clearance", "verified_components": [extra_interlock[0], actuators[0][0]], "hardware_status": "unmeasured", "bench_measurements": []},
        {"test_id": "CTP-03", "title": "Mains Power-Loss Safe-Stop Proof", "target_criteria": "Zero unintended coast/crush on AC plug pull; passive brake/seal holds", "verified_components": ["PSU1", passive_element[0]], "hardware_status": "unmeasured", "bench_measurements": []},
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
        {"id": "PAW_DRV", "label": "Dog-Paced Curved Slat Deck", "domain": "DOM-KINETIC", "safety_role": "passive_mechanical", "spec": "20 curved elastomer slats (<= 3.5 mm gap), 0 motors, instant stop when dog pauses", "hardware_status": "unmeasured"},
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
            occupancy_spec="4x NC deck load-cell/reed switches wired in dual series STO channels",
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
                "affected_components": ["FAN1", "SPR_BRK"],
                "hardware_mitigation": "Tachometer loss raises owner fault LED while spring-closed gasketed rotary drum retains primary mechanical seal.",
            },
            estop_without_reset=True,
        )
    elif machine_id == "d02":
        nl = _powered_blueprint(
            "d02",
            profile,
            arch_class="dual_channel_24v_sto_underdeck_washdown",
            supply_spec="120 V AC GFCI outlet -> 5 A fuse -> IEC Class II 24 V DC 12 A SELV PSU (UL 62368-1 ES1)",
            occupancy_spec="4x NC corner load-cell safety relays locking out belt wash & scraper whenever dog is present",
            extra_interlock=("PAW1", "Paw/Tail Apron & E-Stop", "Front/rear roller apron NC switches + latching E-stop mushroom"),
            actuators=[
                ("BELT_M", "Soft-Start Belt Motor", "Torque-limited 24 V brushless belt drive (<= 1.8 m/s) with spring-applied brake"),
                ("SCRP_M", "Under-Deck Scraper Actuator", "24 V linear/rotary scraper strictly below walking deck (0.00 kg overhead)"),
                ("WASH_V", "Under-Deck Rinse & Air-Knife", "24 V NC wash solenoid + heater downstream of 40 C bimetallic cutoff"),
            ],
            odor_blower_spec="Continuous 55 CFM brushless blower pulling negative pressure across 1.8 kg carbon sump",
            passive_element=("SPR_BRK", "Zero-Power Spring Brake", "Electromagnetic fail-safe spring brake locks belt at 0.00 m/s immediately on power loss"),
            passive_link_from="BELT_M",
            passive_link_label="Zero-Power Brake",
            fmea_extra={
                "scenario": "55 CFM sump blower stalls or carbon filter clogs",
                "affected_components": ["FAN1", "SCRP_M"],
                "hardware_mitigation": "Differential pressure/tach fault halts automated wash queuing while enclosed lower sump and sealed bagger drawer slow vapor escape.",
            },
            estop_without_reset=True,
        )
    elif machine_id == "d03":
        nl = _powered_blueprint(
            "d03",
            profile,
            arch_class="dual_channel_24v_sto_wall_foldaway",
            supply_spec="120 V AC GFCI outlet -> 5 A fuse -> IEC Class II 24 V DC 8 A SELV wall-cabinet PSU (UL 62368-1 ES1)",
            occupancy_spec="Dual-NC deck occupancy switches (< 26 kg cap) wired upstream of STO relay",
            extra_interlock=("STOW1", "Deck Fold-Stow NC Switch", "Positive-opening NC switch cuts rotary gate & rinse whenever deck lifts from floor latch"),
            actuators=[
                ("GATE_M", "Compact Drum Gearmotor", "24 V DC rotary trapdoor drive ahead of wall cabinet"),
                ("MIST_V", "Compact Mist-Rinse Valve", "24 V NC mist valve downstream of 40 C mechanical thermal cutoff"),
            ],
            odor_blower_spec="40 CFM vertical wall-cabinet blower drawing through 1.4 kg activated-carbon tower",
            passive_element=("STRUT1", "Gas Struts + Floor Latch", "Hydraulic-damped gas struts prevent uncontrolled deck drop + positive mechanical floor latch"),
            passive_link_from="STOW1",
            passive_link_label="Damped Fold & Latch",
            fmea_extra={
                "scenario": "Deck unlatched or folded upward mid-rinse",
                "affected_components": ["STOW1", "KSAFE1", "STRUT1"],
                "hardware_mitigation": "STOW1 positive-opening NC switch drops KSAFE1 immediately; twin damped struts control fold velocity.",
            },
        )
    elif machine_id == "d04":
        nl = _powered_blueprint(
            "d04",
            profile,
            arch_class="dual_channel_24v_sto_enclosed_pod",
            supply_spec="120 V AC GFCI outlet -> 6 A fuse -> IEC Class II 24 V DC 12 A SELV PSU (UL 62368-1 ES1)",
            occupancy_spec="Dual-NC booth deck load-cells + open-portal optical breakbeam wired to KSAFE1",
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
            estop_without_reset=True,
        )
    elif machine_id == "d05":
        nl = _build_d05_passive_blueprint(profile)
    elif machine_id == "d06":
        nl = _powered_blueprint(
            "d06",
            profile,
            arch_class="industrial_240v_sto_commercial_tunnel",
            supply_spec="240 V AC commercial GFCI washdown breaker -> isolated 48 V / 24 V industrial safety PSU",
            occupancy_spec="Dual IP67 entry/exit light curtains + dual floor weight pads in series on industrial STO contactor",
            extra_interlock=("PULL1", "Dual-End E-Stop Pull Cords", "Positive-opening emergency pull-cord switches spanning both tunnel ends"),
            actuators=[
                ("CONV_M", "Heavy Conveyor Motor", "48 V industrial washdown slat conveyor drive (<= 65 kg dogs)"),
                ("MAC_P", "Plumbed Macerator & Flush", "Sanitary P-trap flush solenoid and macerator drain pump"),
                ("UVC_H", "Interlocked UV-C & Hot Rinse", "Overhead UV-C sanitizer hood + hot-rinse rail gated by KSAFE1 + 40 C wash cutoff"),
            ],
            odor_blower_spec="120 CFM commercial rooftop exhaust + 3.2 kg activated-carbon bank",
            passive_element=("UV_SH", "Fail-Closed UV-C Shutter", "Spring-loaded opaque stainless shutter physically blocks UV-C tube whenever KSAFE1 opens or power drops"),
            passive_link_from="UVC_H",
            passive_link_label="Fail-Closed UV Shutter",
            fmea_extra={
                "scenario": "Dog enters tunnel while UV-C sanitize cycle is armed",
                "affected_components": ["OCC1", "KSAFE1", "UV_SH", "UVC_H"],
                "hardware_mitigation": "IP67 light curtains + weight pads open KSAFE1 directly, de-energizing UV-C ballast and snapping mechanical shutter closed.",
            },
        )
    else:
        raise SchemaValidationError(f"Unsupported machine_id for safety_wiring: {machine_id!r}")
    return validate_safety_wiring(nl, machine_id, profile)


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

    nets = payload.get("nets", [])
    if not nets:
        raise SchemaValidationError(f"{src}: nets cannot be empty")
    for n in nets:
        if n["from_id"] not in comp_ids or n["to_id"] not in comp_ids:
            raise SchemaValidationError(
                f"{src}: net {n['net_id']!r} references unknown component ({n['from_id']} -> {n['to_id']})"
            )

    if electronics_req:
        # Review Focus #3: MCU logic cannot drive hardware_cutoff; every DOM-ACT actuator
        # must be gated by a hardware_cutoff without any direct power_source bypass.
        for n in nets:
            src_role = comp_by_id[n["from_id"]]["safety_role"]
            dst_comp = comp_by_id[n["to_id"]]
            if src_role == "logic_non_safety" and dst_comp["safety_role"] == "hardware_cutoff":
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

    fmea = payload.get("single_fault_fmea", [])
    if len(fmea) < 5:
        raise SchemaValidationError(f"{src}: single_fault_fmea requires >= 5 scenarios")
    for row in fmea:
        if row.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: FMEA {row['fault_id']!r} must be 'unmeasured'")
        for cid in row["affected_components"]:
            if cid not in comp_ids:
                raise SchemaValidationError(f"{src}: FMEA {row['fault_id']!r} unknown component {cid!r}")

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


def _word_truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    cut = text[: max_len - 1].rsplit(" ", 1)[0]
    return (cut if cut else text[: max_len - 1]) + "…"


def render_safety_schematic_svg(netlist: dict[str, Any]) -> str:
    """Render a clean vector SVG hardware safety architecture schematic (stdlib-only).

    Uses 3-line component boxes (248x62 px) to prevent text overflow, staggered
    inter-row/bypass orthogonal routing channels, and a top SVG pill-label layer
    drawn after component boxes so no net label is occluded.
    """
    width, height = 1220, 780
    domains = netlist["power_domains"]
    components = netlist["components"]
    nets = netlist["nets"]

    by_dom: dict[str, list[dict[str, Any]]] = {d["domain_id"]: [] for d in domains}
    for c in components:
        by_dom[c["domain"]].append(c)

    top_margin = 84.0
    usable_h = 560.0
    row_h = usable_h / max(1, len(domains))
    box_w, box_h = 248.0, 56.0

    coords: dict[str, tuple[float, float]] = {}
    dom_row_idx: dict[str, int] = {}
    dom_col_idx: dict[str, int] = {}
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        "<defs>",
        '  <marker id="arrow-sto" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#ef4444"/></marker>',
        '  <marker id="arrow-pwr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/></marker>',
        '  <marker id="arrow-act" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/></marker>',
        '  <marker id="arrow-mech" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e"/></marker>',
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
        svg.append(
            f'<rect x="16" y="{y0 + 3:.1f}" width="{width - 32}" height="{row_h - 8:.1f}" rx="8" fill="#101826" stroke="{stroke}" stroke-width="1.2"{dash}/>'
        )
        svg.append(
            f'<text x="28" y="{y0 + 19:.1f}" fill="#38bdf8" font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" font-weight="700">{html.escape(d["domain_id"])}: {html.escape(d["name"])}</text>'
        )
        dom_comps = by_dom[d["domain_id"]]
        n_c = max(1, len(dom_comps))
        spacing = (width - 96.0) / n_c
        for j, c in enumerate(dom_comps):
            cx = 48.0 + spacing * (j + 0.5)
            cy = y0 + row_h * 0.59
            coords[c["id"]] = (cx, cy)
            dom_row_idx[c["id"]] = idx
            dom_col_idx[c["id"]] = j

    net_styles = {
        "safety_sto": ("#ef4444", "2.2", "", "url(#arrow-sto)"),
        "power_supply": ("#f59e0b", "2.0", "", "url(#arrow-pwr)"),
        "switched_actuator": ("#38bdf8", "2.0", "", "url(#arrow-act)"),
        "mechanical_link": ("#22c55e", "2.0", "", "url(#arrow-mech)"),
        "non_safety_cmd": ("#94a3b8", "1.6", ' stroke-dasharray="5 4"', "url(#arrow-cmd)"),
    }

    label_pills: list[tuple[float, float, str, str]] = []
    for n_idx, n in enumerate(nets):
        fid, tid = n["from_id"], n["to_id"]
        x1, y1 = coords[fid]
        x2, y2 = coords[tid]
        r1, r2 = dom_row_idx[fid], dom_row_idx[tid]
        c1, c2 = dom_col_idx[fid], dom_col_idx[tid]
        col, sw, dash, marker = net_styles.get(n["signal_type"], ("#94a3b8", "1.8", "", "url(#arrow-cmd)"))

        if r1 == r2 and abs(c2 - c1) == 1:
            sx = x1 + (box_w / 2 if x2 > x1 else -box_w / 2)
            ex = x2 + (-box_w / 2 if x2 > x1 else box_w / 2)
            svg.append(
                f'<line x1="{sx:.1f}" y1="{y1:.1f}" x2="{ex:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{sw}"{dash} marker-end="{marker}"/>'
            )
            label_pills.append(((sx + ex) / 2.0, y1 - 12.0, n["label"], col))
        elif r1 == r2:
            # Non-adjacent same-row net routes cleanly along lower bypass channel below boxes
            chan_y = y1 + box_h / 2 + 12.0 + (n_idx % 2) * 8.0
            sx = x1 + 16.0
            ex = x2 - 16.0
            svg.append(
                f'<path d="M {sx:.1f} {y1 + box_h/2:.1f} L {sx:.1f} {chan_y:.1f} L {ex:.1f} {chan_y:.1f} L {ex:.1f} {y2 + box_h/2:.1f}" fill="none" stroke="{col}" stroke-width="{sw}"{dash} marker-end="{marker}"/>'
            )
            label_pills.append(((sx + ex) / 2.0, chan_y - 2.0, n["label"], col))
        else:
            # Staggered vertical-exit & inter-row horizontal channel so nets never overlap
            going_down = y2 > y1
            x_off = ((n_idx % 5) - 2) * 18.0
            sx = x1 + x_off
            ex = x2 + x_off * 0.5
            sy = y1 + (box_h / 2 if going_down else -box_h / 2)
            ey = y2 + (-box_h / 2 if going_down else box_h / 2)
            lane_y = (
                top_margin + (r1 + 1) * row_h - 4.0
                if going_down
                else top_margin + r1 * row_h + 4.0
            ) + ((n_idx % 3) - 1) * 7.0
            if abs(r2 - r1) > 1:
                # Route multi-row long spans along right margin gutter to avoid intermediate boxes
                gutter_x = width - 44.0 - (n_idx % 4) * 14.0
                svg.append(
                    f'<path d="M {sx:.1f} {sy:.1f} L {sx:.1f} {lane_y:.1f} L {gutter_x:.1f} {lane_y:.1f} L {gutter_x:.1f} {ey - (14.0 if going_down else -14.0):.1f} L {ex:.1f} {ey - (14.0 if going_down else -14.0):.1f} L {ex:.1f} {ey:.1f}" fill="none" stroke="{col}" stroke-width="{sw}"{dash} marker-end="{marker}"/>'
                )
                label_pills.append(((sx + gutter_x) * 0.52, lane_y - 2.0, n["label"], col))
            else:
                svg.append(
                    f'<path d="M {sx:.1f} {sy:.1f} L {sx:.1f} {lane_y:.1f} L {ex:.1f} {lane_y:.1f} L {ex:.1f} {ey:.1f}" fill="none" stroke="{col}" stroke-width="{sw}"{dash} marker-end="{marker}"/>'
                )
                label_pills.append(((sx + ex) / 2.0, lane_y - 2.0, n["label"], col))

    # Component blocks (drawn above wire channels, 3 crisp non-overflowing lines)
    for c in components:
        cx, cy = coords[c["id"]]
        fill, stroke = ROLE_COLORS[c["safety_role"]]
        dash = ' stroke-dasharray="4 3"' if c["safety_role"] == "logic_non_safety" else ""
        short_lbl = _word_truncate(str(c["label"]), 30)
        svg.append(
            f'<rect x="{cx - box_w/2:.1f}" y="{cy - box_h/2:.1f}" width="{box_w}" height="{box_h}" rx="7" fill="{fill}" stroke="{stroke}" stroke-width="1.8"{dash}/>'
        )
        svg.append(
            f'<text x="{cx:.1f}" y="{cy - 13:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10" font-weight="700">{html.escape(c["id"])}</text>'
        )
        svg.append(
            f'<text x="{cx:.1f}" y="{cy + 3:.1f}" text-anchor="middle" data-role="comp-label" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="11" font-weight="700">{html.escape(short_lbl)}</text>'
        )
        svg.append(
            f'<text x="{cx:.1f}" y="{cy + 19:.1f}" text-anchor="middle" fill="{stroke}" font-family="ui-monospace,monospace" font-size="9">{html.escape(c["safety_role"].upper())}</text>'
        )

    # Top layer: net label pills drawn AFTER component boxes with collision avoidance
    placed_pills: list[tuple[float, float, float, float]] = []

    def _overlaps_any(rx0: float, ry0: float, rx1: float, ry1: float) -> bool:
        for px0, py0, px1, py1 in placed_pills:
            if rx0 < px1 and rx1 > px0 and ry0 < py1 and ry1 > py0:
                return True
        return False

    for lx, ly, ltxt, lcol in label_pills:
        pw = max(68.0, len(ltxt) * 6.0 + 12.0)
        ph = 15.0
        base_x = max(24.0 + pw / 2.0, min(width - 24.0 - pw / 2.0, lx))
        chosen_x, chosen_y = base_x, ly
        found = False
        for dy in (0.0, -18.0, 18.0, -36.0, 36.0):
            for dx in (0.0, -85.0, 85.0, -170.0, 170.0, -255.0, 255.0, -340.0, 340.0):
                cx = max(24.0 + pw / 2.0, min(width - 24.0 - pw / 2.0, base_x + dx))
                cy = max(top_margin + 12.0, min(top_margin + usable_h - 6.0, ly + dy))
                rx0, ry0 = cx - pw / 2.0 - 3.0, cy - 10.0 - 2.0
                rx1, ry1 = cx + pw / 2.0 + 3.0, cy - 10.0 + ph + 2.0
                if not _overlaps_any(rx0, ry0, rx1, ry1):
                    chosen_x, chosen_y = cx, cy
                    placed_pills.append((rx0, ry0, rx1, ry1))
                    found = True
                    break
            if found:
                break
        if not found:
            placed_pills.append(
                (chosen_x - pw / 2.0, chosen_y - 10.0, chosen_x + pw / 2.0, chosen_y - 10.0 + ph)
            )
        svg.append(
            f'<rect data-role="net-pill" x="{chosen_x - pw/2:.1f}" y="{chosen_y - 10.0:.1f}" width="{pw:.1f}" height="{ph:.0f}" rx="4" fill="#0b1018" fill-opacity="0.94" stroke="{lcol}" stroke-width="0.8"/>'
        )
        svg.append(
            f'<text x="{chosen_x:.1f}" y="{chosen_y + 1.0:.1f}" text-anchor="middle" fill="{lcol}" font-family="ui-monospace,monospace" font-size="9.5">{html.escape(ltxt)}</text>'
        )

    # Legend & FMEA summary footer
    fy = top_margin + usable_h + 14.0
    svg.append(
        f'<rect x="16" y="{fy:.1f}" width="{width - 32}" height="106" rx="8" fill="#131c2a" stroke="#334155" stroke-width="1.2"/>'
    )
    svg.append(
        f'<text x="30" y="{fy + 22:.1f}" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">Single-Fault FMEA Coverage ({len(netlist["single_fault_fmea"])} Scenarios) &amp; Legend</text>'
    )
    legend = [
        ("Power Source", "#f59e0b"),
        ("Hardware STO Cutoff", "#ef4444"),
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
        "| ID | Safety Architecture | Reconciled Mass | CAD Parts | Unmodeled Fasteners (`cad_modeled: false`) | FMEA Cases | Hardware Schematic |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for mid in EXPECTED_MACHINE_IDS:
        nl = netlists[mid]
        bom = boms[mid]
        tot = bom["cad_bom_totals"]
        lines.append(
            f"| **{nl['code']}** | `{nl['architecture_class']}` | `{tot['total_estimated_mass_kg']:.1f} kg` (Δ `{tot['mass_delta_kg']:+.2f}`) | "
            f"`{tot['part_count']}` | `{len(bom['cots_fastener_schedule'])}` schedules | `{len(nl['single_fault_fmea'])}` | "
            f"[SVG](schematics/{mid}_safety_schematic.svg) / [`safety-wiring.json`](../machines/{mid}/safety-wiring.json) |"
        )

    lines.extend(
        [
            "",
            "## 2. Flagship Contrast: `D02` Hardware-STO vs. `D05` Zero-Electronics Mechanical Interlock",
            "",
            "### `D02` Under-Deck Washdown Belt (Automated Tier A Flagship)",
            "![D02 Safety Schematic](schematics/d02_safety_schematic.svg)",
            "",
            "### `D05` Zero-Electronics Passive Gravity-Slat Unit (0 W Track 2 Champion)",
            "![D05 Safety Schematic](schematics/d05_safety_schematic.svg)",
            "",
            "## 3. Canine Test Protocol Traceability (`CTP-01`–`CTP-06` — All `unmeasured`)",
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
            "## 4. Verification Commands",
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
