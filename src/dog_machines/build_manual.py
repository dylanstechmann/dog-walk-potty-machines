"""Zero-dependency D01-D06 build manual, wiring harness/linkage & shop checklist compiler.

Compiles & strictly validates from the tracked engineering ledgers
(sub-bom.json, safety-wiring.json, plus dxf-pack.json, bench-prototype-pack.json,
printable-stl-pack.json, and bench_logs/{d01..d05}_ctp_template.json for residential D01-D05):
  - machines/{d01..d06}/build-manual.json
  - docs/manuals/{d01..d04,d06}_harness_diagram.svg & d05_linkage_diagram.svg
  - docs/{D01..D06}_BUILD_AND_WIRING_MANUAL.md
  - docs/{D01..D06}_SHOP_CHECKLIST.md

Honest Status Boundary: all outputs strictly retain simulation_only=true,
physical_operation_authorized=false, manufacturing_release=false,
human_review_required=true, veterinary_or_animal_tested=false,
hardware_status="unmeasured", and bench_measurements=[].
"""

from __future__ import annotations

import argparse
import html
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from dog_machines import belts, deck_switches, fold_deck, splash_wing
from dog_machines.bench_intake import build_blank_intake_template, grade_bench_record
from dog_machines.bench_pack import GRATES, validate_all_bench_packs
from dog_machines.home_fit import MACHINE_POWER_PROFILES_W
from dog_machines.ledger import (
    humanize_criteria_text,
    loads_strict_json,
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.printable_stls import validate_tracked_printable_pack
from dog_machines.safety_relay import RELAY_DROP_MS
from dog_machines.safety_wiring import BRAKE_GRIP_MS, STATUS_PARTS
from dog_machines.schemas import (
    BUILD_MANUAL_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)
from dog_machines.sub_bom import describe_rating, part_label
from dog_machines.test_rig import protocol_fixtures
from dog_machines.wash_controller import DIAL_SOUND_V, DIAL_TURN_V, RULES, SKEW_MS, in_words

RESIDENTIAL_MANUAL_MACHINES: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")
BUILD_MANUAL_MACHINES: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05", "d06")
EXPECTED_SOURCE_ARTIFACT_KEYS: frozenset[str] = frozenset(
    {
        "sub_bom",
        "safety_wiring",
        "dxf_pack",
        "bench_pack",
        "printable_stl_pack",
        "ctp_template",
        "dxf_plate_ids",
        "printable_part_names",
        "cad_part_count",
        "safety_net_count",
    }
)
# Explicit D06 48 V DC conveyor rail endpoints (strictly isolated from 24 V DC / 5 V LPS / 240 V AC).
D06_48V_ENDS: frozenset[str] = frozenset(
    {
        "PSU1:+48V",
        "PSU1:0V_48V",
        "CONV_M:+48V",
        "CONV_M:0V_48V",
        "TB4:0V_48V_RETURN",
        "KEST1:13",
        "KEST1:14",
        "KSAFE1:13",
        "KSAFE1:14",
        "KWALK1:13",
        "KWALK1:14",
    }
)

# Conservative UL 1015 / UL 2464 enclosed chassis-wiring ampacity (A) at 40 C ambient
AWG_AMPACITY_A: dict[int, float] = {
    14: 20.0,
    16: 16.0,
    18: 12.0,
    20: 7.5,
    22: 5.0,
    24: 2.5,
}

# Pre-defined instrument kits mapped to each CTP protocol
_D01_CTP_INSTRUMENTS: dict[str, str] = {
    "CTP-01": "2-channel digital storage oscilloscope or optical drop timer (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight",
    "CTP-02": "Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set",
    "CTP-03": "Optical/stopwatch timer (0.01 s res) on sto_drop_timer_mount, GFCI switched outlet, multimeter on TB4 DOM-ACT bus",
    "CTP-04": "Calibrated K-type thermocouple meter (+/- 0.5 C), 500 mL graduated cylinder + saline water, cobalt-chloride moisture strips in PSU bay",
    "CTP-05": "Calibrated vane/hot-wire anemometer (0.05 m/s res), theatrical/HVAC smoke pencil",
    "CTP-06": "Calibrated 67.5 kg deadweights (1.5x max dog mass), digital inclinometer (+/- 0.1 deg), 150 N push-pull force gauge, straightedge",
}

_D02_CTP_INSTRUMENTS: dict[str, str] = {
    "CTP-01": "2-channel digital storage oscilloscope or optical drop timer (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight",
    "CTP-02": "Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set",
    "CTP-03": "Chalk/tape belt-travel index scale (1 mm res), high-speed phone/optical timer, GFCI switched outlet",
    "CTP-04": "Calibrated K-type thermocouple meter (+/- 0.5 C), 500 mL graduated cylinder + saline water, cobalt-chloride moisture strips in PSU bay",
    "CTP-05": "Calibrated vane/hot-wire anemometer (0.05 m/s res), theatrical/HVAC smoke pencil",
    "CTP-06": "Calibrated 67.5 kg deadweights (1.5x max dog mass), digital inclinometer (+/- 0.1 deg), 150 N push-pull force gauge, straightedge",
}

_D03_CTP_INSTRUMENTS: dict[str, str] = {
    "CTP-01": "2-channel digital storage oscilloscope or optical drop timer (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight",
    "CTP-02": "Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set",
    "CTP-03": "Digital angle-rate gauge / smartphone IMU gyro (deg/s), GFCI switched outlet, multimeter on TB4 DOM-ACT bus",
    "CTP-04": "Calibrated K-type thermocouple meter (+/- 0.5 C), 500 mL graduated cylinder + saline water, moisture strips in upper PSU bay",
    "CTP-05": "Calibrated vane/hot-wire anemometer (0.05 m/s res), theatrical/HVAC smoke pencil",
    "CTP-06": "Calibrated 39.0 kg deadweights (1.5x 26 kg cap), digital inclinometer (+/- 0.1 deg), 16 in stud finder + torque wrench",
}

_D04_CTP_INSTRUMENTS: dict[str, str] = {
    "CTP-01": "2-channel digital storage oscilloscope or optical drop timer (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight",
    "CTP-02": "Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set",
    "CTP-03": "High-speed optical/stopwatch timer (0.01 s res) on rooftop LOUV1 damper & rotary drum, GFCI switched outlet, multimeter on TB4",
    "CTP-04": "Calibrated K-type thermocouple meter (+/- 0.5 C), 500 mL graduated cylinder + saline water, moisture strips in PSU bay",
    "CTP-05": "Calibrated vane/hot-wire anemometer (0.05 m/s res), theatrical/HVAC smoke pencil, Class-2 SPL acoustic meter (dBA)",
    "CTP-06": "Calibrated 72.0 kg deadweights (1.5x 48 kg cap), digital inclinometer (+/- 0.1 deg), caster-lock check, straightedge",
}

_D05_CTP_INSTRUMENTS: dict[str, str] = {
    "CTP-01": "Calibrated 5.0 kg deadweight, 200 N crane scale / force gauge + pedal_abuse_load_adapter, digital angle gauge (<= 0.2 deg res)",
    "CTP-02": "Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine (paw_pinch_go_nogo_gauge), feeler gauge set",
    "CTP-03": "Optical/stopwatch timer (0.01 s res) on sto_drop_timer_mount, 0.1 mm feeler strip for EPDM perimeter gasket check",
    "CTP-04": "500 mL graduated cylinder + dyed water, dry blotting paper beneath birch/stainless drip tray perimeter",
    "CTP-05": "Millimeter depth ruler (1 mm res) for U-trap water seal head, manual charcoal cassette removal check",
    "CTP-06": "Calibrated 67.5 kg deadweights, digital inclinometer (+/- 0.1 deg), K-type thermocouple meter (+/- 0.5 C), 20 min timer + spin driver",
}

_D06_CTP_INSTRUMENTS: dict[str, str] = {
    "CTP-01": "2-channel digital storage oscilloscope (<= 1 ms res), True-RMS multimeter, calibrated 5.0 kg deadweight + light-curtain opaque test rod",
    "CTP-02": "Stepped 3.0/3.5/4.0 mm paw-pinch gauge + 12 mm probe spine, feeler gauge set, pull-cord tension gauge",
    "CTP-03": "Chalk/tape conveyor-travel scale (1 mm res), high-speed optical timer for SPR_BRK & UV_SH shutter closure, 240 V GFCI disconnect",
    "CTP-04": "Calibrated K-type thermocouple meter (+/- 0.5 C), commercial washdown spray test + moisture strips in IP65 electrical bay",
    "CTP-05": "Calibrated vane/hot-wire anemometer (0.05 m/s res), HVAC smoke pencil across tunnel entry/exit portals",
    "CTP-06": "Calibrated 97.5 kg deadweights (1.5x 65 kg cap), digital inclinometer (+/- 0.1 deg), concrete-anchor torque wrench (M12x100)",
}


def _mcu_terminals(wires: list[dict[str, Any]]) -> str:
    """The TB2 terminals MCU1 uses, such as '7-11 and 15-17'."""
    used = {int(w["via_terminal_block"][4:]) for w in wires if "MCU1" in (w["from_component"], w["to_component"])}
    return _terminal_ranges(used).replace(" ", " and ")


def _wire(
    *,
    wire_id: str,
    net_id: str,
    from_component: str,
    from_terminal: str,
    via_terminal_block: str,
    to_component: str,
    to_terminal: str,
    awg: int,
    circuit_max_current_a: float,
    fuse_id: str,
    fuse_rating_a: float,
    insulation_color: str,
    termination: str,
    routing_note: str,
) -> dict[str, Any]:
    return {
        "wire_id": wire_id,
        "net_id": net_id,
        "from_component": from_component,
        "from_terminal": from_terminal,
        "via_terminal_block": via_terminal_block,
        "to_component": to_component,
        "to_terminal": to_terminal,
        "awg": awg,
        "ampacity_a": AWG_AMPACITY_A[awg],
        "circuit_max_current_a": round(circuit_max_current_a, 2),
        "fuse_id": fuse_id,
        "fuse_rating_a": round(fuse_rating_a, 2),
        "insulation_color": insulation_color,
        "termination": termination,
        "routing_note": routing_note,
    }


def _add_relay_wires(
    code: str,
    terminal_blocks: list[dict[str, Any]],
    wiring_harness: list[dict[str, Any]],
    *,
    estop_id: str,
    more_commands: tuple[str, ...],
    reports: tuple[str, ...] = ("TEMP1",),
    has_walk_key: bool = False,
    has_fold_switch: bool = False,
) -> None:
    """Append the relay wires, extra load commands, walk-belt brake wires, status wires, and D06's isolated 48 V TB2 bank.

    Each new wire gets a new terminal unless it names one. Sizes, currents and fuses are copied from the wires that
    already feed KSAFE1, its loops and the first command.
    """
    is_d06 = code == "D06"
    by_id = {w["wire_id"]: w for w in wiring_harness}
    feed, coil, coil_0v, loop = (by_id[f"W-{code}-{n}"] for n in ("03", "05", "06", "09"))
    logic = wiring_harness[-1]
    f4_label = f"{logic['fuse_rating_a']:g} A"
    status, signal = ({**logic, "circuit_max_current_a": amps} for amps in (0.02, 0.01))
    plus, zero = coil["from_terminal"], coil_0v["to_terminal"]
    logic_plus = next(w["from_terminal"] for w in wiring_harness if w["to_terminal"] == "5V_BUCK_IN")
    logic_zero = next(w["to_terminal"] for w in wiring_harness if w["from_terminal"] == "5V_BUCK_0V")
    belt_name = "CONV_M" if is_d06 else "BELT_M"
    belt_plus = "+48V" if is_d06 else "+24V"
    kest_24v_out = "44" if is_d06 else "14"
    commons = "23/33/43" if is_d06 else ("13/23/33/43" if has_walk_key else "13/23")
    # net, from, terminal block, to, size and fuse, color, terminal label, routing note
    rows: list[tuple[str, str, str, str, dict[str, Any], str, str, str]] = [
        ("SENSE", "MCU1:CMD_ANY", "TB2", "KCMD1:A1", logic, "Slate/Yellow (Command Sense 1)",
         "KCMD1 Coil Supply, On While Any MCU1 Command Is On", "Diode-OR 1 of every MCU1 command output, taken after the drivers"),
        ("SENSE", "KCMD1:A2", "TB2", "MCU1:CMD_0V", logic, "Slate/Blue (Command Sense 1 0 V)",
         "KCMD1 Coil Return", "The KCMD1 coil stays isolated from its contacts on TB3"),
        ("SENSE2", "MCU1:CMD_ANY2", "TB2", "KCMD2:A1", logic, "Slate/Orange (Command Sense 2)",
         "KCMD2 Coil Supply, On While Any MCU1 Command Is On", "Independent diode-OR 2 of every MCU1 command output, taken after the drivers"),
        ("SENSE2", "KCMD2:A2", "TB2", "MCU1:CMD_0V2", logic, "Slate/Green (Command Sense 2 0 V)",
         "KCMD2 Coil Return", "The KCMD2 coil stays isolated from its contacts on TB3"),
        ("INH1", "KSAFE1:Y1", "TB3", "KCMD1:11", loop, "Pink (KSAFE1 Start Loop)",
         "KSAFE1 Start Loop Out (KSAFE1:Y1 -> KCMD1:11 NC)", "KCMD1 opens this start loop while any command is on"),
        ("INH1", "KCMD1:12", "TB3", "KCMD2:11", loop, "Pink/White (KSAFE1 Start Loop Mid)",
         "KSAFE1 Start Loop Mid-Series (KCMD1:12 -> KCMD2:11 NC)", "Series link from KCMD1 into KCMD2 so a single welded NC contact still blocks restart"),
        ("INH1B", "KCMD2:12", "TB3", "KSAFE1:Y2", loop, "Pink/Gray (KSAFE1 Start Loop Ret)",
         "KSAFE1 Start Loop Return (KCMD2:12 -> KSAFE1:Y2)", "KSAFE1 can close only while both KCMD1 and KCMD2 NC contacts are closed"),
        ("EFEED1", f"KEST1:{kest_24v_out}", "TB2", f"KSAFE1:{commons}", feed,
         "Amber/Black (+24 V Wash/Brake After KEST1)" if is_d06 else "Amber/Black (+24 V After KEST1)",
         "+24 V Wash, Macerator & Brake Feed After KEST1 (via F2 15 A)" if is_d06 else "+24 V Main Feed After KEST1",
         "Feeds KSAFE1 24 V NO commons (23/33/43). Dead whenever KEST1 is open" if is_d06 else "Feeds the KSAFE1 NO commons. Dead whenever KEST1 is open"),
        ("PWR", f"PSU1:{plus}", "TB2", "KEST1:A1", coil, "Amber/Red (KEST1 Supply)",
         "+24 V KEST1 Supply A1 (via F5 1 A DIN fuse)", "Shares F5 with the KSAFE1 coil"),
        ("PWR", "KEST1:A2", "TB2", f"PSU1:{zero}", coil_0v, "Blue/Black (KEST1 Supply 0 V)",
         "0 V KEST1 Supply Return A2", "KEST1 supply return"),
        ("INT2", "KEST1:S11", "TB3", f"{estop_id}:CH1_NC_IN", loop, "Yellow (E-Stop Ch1)",
         f"E-Stop Ch1 Out (KEST1:S11 -> {estop_id}:CH1_NC_IN)", f"E-stop Ch1 out to {estop_id}"),
        ("INT2", f"{estop_id}:CH1_NC_OUT", "TB3", "KEST1:S12", loop, "Yellow/White (E-Stop Ch1 Ret)",
         f"E-Stop Ch1 Return ({estop_id}:CH1_NC_OUT -> KEST1:S12)", "E-stop Ch1 return, with no MCU1 tap"),
        ("INT2", "KEST1:S21", "TB3", f"{estop_id}:CH2_NC_IN", loop, "Yellow/Black (E-Stop Ch2)",
         f"E-Stop Ch2 Out (KEST1:S21 -> {estop_id}:CH2_NC_IN)", f"E-stop Ch2 out to the second {estop_id} contact"),
        ("INT2", f"{estop_id}:CH2_NC_OUT", "TB3", "KEST1:S22", loop, "Yellow/Blue (E-Stop Ch2 Ret)",
         f"E-Stop Ch2 Return ({estop_id}:CH2_NC_OUT -> KEST1:S22)", "E-stop Ch2 return, cross-fault monitored"),
    ]
    if is_d06:
        rows += [
            ("RST", "KEST1:S33", "TB3", "RST1:CH1_NO_IN", loop, "Pink/Black (KEST1 Reset Loop)",
             "KEST1 Reset Loop Out (KEST1:S33 -> RST1:CH1_NO_IN)", "Isolated RST1 Block 1; KEST1 closes on button release"),
            ("RST", "RST1:CH1_NO_OUT", "TB3", "KEST1:S34", loop, "Pink/Blue (KEST1 Reset Loop Ret)",
             "KEST1 Reset Loop Return (RST1:CH1_NO_OUT -> KEST1:S34)", "Mount RST1 where the full tunnel interior is in view"),
            ("RST2", "KSAFE1:S33", "TB3", "RST1:CH2_NO_IN", loop, "Violet/Black (KSAFE1 Tunnel-Clear Reset)",
             "KSAFE1 Reset Loop Out (KSAFE1:S33 -> RST1:CH2_NO_IN)", "Isolated RST1 Block 2; second press on clear tunnel closes KSAFE1"),
            ("RST2", "RST1:CH2_NO_OUT", "TB3", "KSAFE1:S34", loop, "Violet/White (KSAFE1 Tunnel-Clear Ret)",
             "KSAFE1 Reset Loop Return (RST1:CH2_NO_OUT -> KSAFE1:S34)", "Galvanically isolated from RST1 Block 1"),
        ]
    else:
        rows += [
            ("RST", "KEST1:S33", "TB3", "RST1:NO_IN", loop, "Pink/Black (Reset Loop)",
             "Reset Loop Out (KEST1:S33 -> RST1:NO_IN)", "Monitored reset. KEST1 closes as RST1 is let go, not as it is pressed"),
            ("RST", "RST1:NO_OUT", "TB3", "KEST1:S34", loop, "Pink/Blue (Reset Loop Ret)",
             "Reset Loop Return (RST1:NO_OUT -> KEST1:S34)", "Mount RST1 where the whole deck is in view"),
        ]
    if has_fold_switch:
        hinge = {**loop, "termination": "Bootlace ferrule + hinge flex loop"}
        rows += [
            ("EFEED1", "KEST1:24", "TB3", "STOW1:CH1_NC_IN", hinge, "Red/Brown (Fold Switch Ch1)",
             "STO Ch1 Fold Switch Link (KEST1:24 -> STOW1:CH1_NC_IN)", "STOW1 opens this loop as the deck lifts, so KSAFE1 cannot run a wash with the deck up"),
            ("EFEED1", "KEST1:34", "TB3", "STOW1:CH2_NC_IN", hinge, "Red/Gray (Fold Switch Ch2)",
             "STO Ch2 Fold Switch Link (KEST1:34 -> STOW1:CH2_NC_IN)", "Second channel of the same fold interlock"),
            ("DECK", f"PSU1:{logic_plus}", "TB2", "STOW1:AUX_NC_IN", {**signal, "termination": hinge["termination"]}, "Gray/Red (Deck Signal +24 V)",
             f"+24 V for the Deck Signal (via F4 {f4_label})", "Feeds the third (NC) STOW1 contact alone"),
            ("DECK", f"PSU1:{logic_plus}", "TB2", "STOW1:AUX_NO_IN", {**signal, "termination": hinge["termination"]}, "Gray/Brown (Deck Up Signal +24 V)",
             f"+24 V for the Deck-Up Signal (via F4 {f4_label})", "Feeds the fourth (NO) STOW1 contact alone"),
        ]
    if has_walk_key:
        belt = by_id[f"W-{code}-15"]
        release = {
            **loop,
            "circuit_max_current_a": 1.5 if is_d06 else 1.25,
            "fuse_id": "F10",
            "fuse_rating_a": 3.0 if is_d06 else 2.0,
            "termination": "0.5 mm^2 insulated ferrule + IP67 2-pin",
        }
        walk_feed = (
            {**feed, "circuit_max_current_a": release["circuit_max_current_a"]}
            if is_d06
            else {**feed, "circuit_max_current_a": belt["circuit_max_current_a"] + release["circuit_max_current_a"]}
        )
        walk_coil, walk_loop = {**coil, "fuse_id": "F9"}, {**loop, "fuse_id": "F9"}
        rows += [
            ("EFEED1", "KEST1:24", "TB3", "WKEY1:CH1_NC_IN", loop, "Red/Brown (Walk Key NC Ch1)",
             "STO Ch1 Walk Key Link (KEST1:24 -> WKEY1:CH1_NC_IN)", "WKEY1 opens this loop while the walk key is in, so KSAFE1 cannot run a wash"),
            ("EFEED1", "KEST1:34", "TB3", "WKEY1:CH2_NC_IN", loop, "Red/Gray (Walk Key NC Ch2)",
             "STO Ch2 Walk Key Link (KEST1:34 -> WKEY1:CH2_NC_IN)", "Second channel of the same walk key interlock"),
            ("EFEED2", f"KEST1:{kest_24v_out}", "TB2", "KWALK1:23" if is_d06 else "KWALK1:13/23", walk_feed,
             "Amber/Blue (+24 V Walk Brake Feed)" if is_d06 else "Amber/Blue (+24 V Walk Feed)",
             "+24 V KWALK1 Brake Feed After KEST1 (via F2 15 A)" if is_d06 else "+24 V KWALK1 Belt and Brake Feed After KEST1",
             "24 V walk-mode feed to KWALK1:23 for SPR_BRK only; separate from 48 V" if is_d06 else "Belt and brake feed for walk mode. Dead whenever KEST1 is open"),
            ("EFEED2", f"KEST1:{kest_24v_out}", "TB2", "KWALK1:A1", walk_coil, "Amber/Yellow (KWALK1 Supply)",
             "+24 V KWALK1 Supply A1 After KEST1 (via F9 1 A DIN fuse)", "KWALK1 loses its supply as KEST1 opens, so the E-stop also stops the belt in walk mode"),
            ("PWR", "KWALK1:A2", "TB2", f"PSU1:{zero}", walk_coil, "Blue/Yellow (KWALK1 Supply 0 V)",
             "0 V KWALK1 Supply Return A2", "KWALK1 supply return"),
            ("WKEY2", "KWALK1:S11", "TB3", "WKEY1:CH1_NO_IN", walk_loop, "Tan (Walk Key Ch1)",
             "Walk Key Ch1 Out (KWALK1:S11 -> WKEY1:CH1_NO_IN)", "Closed only while the walk key is in"),
            ("WKEY2", "WKEY1:CH1_NO_OUT", "TB3", "KWALK1:S12", walk_loop, "Tan/White (Walk Key Ch1 Ret)",
             "Walk Key Ch1 Return (WKEY1:CH1_NO_OUT -> KWALK1:S12)", "Pulling the key opens this channel and stops the belt"),
            ("WKEY2", "KWALK1:S21", "TB3", "WKEY1:CH2_NO_IN", walk_loop, "Tan/Black (Walk Key Ch2)",
             "Walk Key Ch2 Out (KWALK1:S21 -> WKEY1:CH2_NO_IN)", "Second walk key channel"),
            ("WKEY2", "WKEY1:CH2_NO_OUT", "TB3", "KWALK1:S22", walk_loop, "Tan/Blue (Walk Key Ch2 Ret)",
             "Walk Key Ch2 Return (WKEY1:CH2_NO_OUT -> KWALK1:S22)", "Second walk key channel, cross-fault monitored"),
            ("WALK", "KWALK1:14", "TB4:1", f"{belt_name}:{belt_plus}", belt,
             "Sky Blue/White (Walk-Mode 48 V Conveyor)" if is_d06 else "Sky Blue/White (Walk-Mode Belt)",
             "", "Joins the KSAFE1 48 V conveyor feed at TB4:1, ahead of F6. Feeds no 24 V load" if is_d06 else "Joins the KSAFE1 belt feed at TB4:1, ahead of F6. Feeds no other actuator"),
            ("INH2", "KWALK1:Y1", "TB3", "KCMD1:21", walk_loop, "Pink/Red (KWALK1 Start Loop)",
             "KWALK1 Start Loop Out (KWALK1:Y1 -> KCMD1:21 NC)", "KCMD1 opens this start loop while any command is on"),
            ("INH2", "KCMD1:22", "TB3", "KCMD2:21", walk_loop, "Pink/Yellow (KWALK1 Start Loop Mid)",
             "KWALK1 Start Loop Mid-Series (KCMD1:22 -> KCMD2:21 NC)", "Series link from KCMD1 into KCMD2 so a single welded NC contact still blocks walk restart"),
            ("INH2B", "KCMD2:22", "TB3", "KWALK1:Y2", walk_loop, "Pink/Green (KWALK1 Start Loop Ret)",
             "KWALK1 Start Loop Return (KCMD2:22 -> KWALK1:Y2)", "KWALK1 can close only while both KCMD1 and KCMD2 NC contacts are closed"),
        ]
    # Keep all +24 V dry-contact supply feeds grouped with the TB2 supply bank (clear of MCU1 logic terminals).
    relay_signal = {**signal, "fuse_id": coil["fuse_id"], "fuse_rating_a": coil["fuse_rating_a"]}
    signals = [("KEST1", relay_signal, "Yellow"), ("KSAFE1", relay_signal, "Pink")]
    if has_walk_key:
        signals.append(("KWALK1", {**relay_signal, "fuse_id": "F9"}, "Tan"))
    for relay, _like, color in signals:
        name = relay[:-1]
        nc_in, nc_out = ("51", "52") if ((relay == "KSAFE1" and has_walk_key) or (relay == "KEST1" and is_d06)) else ("41", "42")
        rows.append(
            (name, f"PSU1:{logic_plus}", "TB2", f"{relay}:{nc_in}", signal, f"Gray/{color}/Red ({relay} NC Aux +24 V)",
             f"+24 V for {relay} NC Aux {nc_in} (via F4 {f4_label})",
             f"Feeds the potential-free {relay}:{nc_in}-{nc_out} NC auxiliary contact alone (separate from safety contacts)")
        )
    for kcmd, net_edm, color in (("KCMD1", "EDM1", "Slate/Red"), ("KCMD2", "EDM2", "Slate/White")):
        rows.append(
            (net_edm, f"PSU1:{logic_plus}", "TB2", f"{kcmd}:33", signal, f"{color} ({kcmd} EDM NO +24 V)",
             f"+24 V for {kcmd} Forcibly-Guided NO EDM 33 (via F4 {f4_label})",
             f"Feeds the mechanically linked {kcmd}:33-34 NO EDM contact alone (separate from TB3 start-loop NC contacts)")
        )
    for idx, (load, color) in enumerate(zip(more_commands, ("Violet/Yellow", "Violet/Blue")), start=2):
        rows.append(
            (f"CMD{idx}", f"MCU1:OPTO_TX{idx}", "TB2", f"{load}:EN", logic, f"{color} (Opto Non-Safety {idx})",
             f"Isolated Optocoupled MCU1 -> {load} EN Signal Pair (non-safety)",
             f"Optocoupled non-safety enable to {load}. KCMD1 and KCMD2 sense this command too")
        )
    if has_walk_key:
        f10_label = f"{release['fuse_rating_a']:g} A"
        rows += [
            ("BRAKE1", "KSAFE1:44", "TB4", "SPR_BRK:+24V", release, "Sky Blue/Red (Brake Release)",
             f"Switched Brake Release +24 V (via F10 {f10_label} DIN fuse)",
             f"The brake has its own contact, so charge left in {belt_name} cannot hold it open. Fit its varistor at the coil"),
            ("BRAKE2", "KWALK1:24", "TB4:8", "SPR_BRK:+24V", release, "Sky Blue/Yellow (Walk-Mode Brake Release)",
             "", "Joins the KSAFE1 brake feed at TB4:8, ahead of F10. Never bridge TB4:8 to TB4:1"),
            ("BRAKE3", "SPR_BRK:0V", "TB4", f"{belt_name}:BRK_OUT", release, "Dark Blue/Red (Brake 0 V Side)",
             f"Brake 0 V Side, Switched by {'Isolated CONV_M:BRK_OUT' if is_d06 else 'BELT_M'}",
             "Isolated 24 V dry-contact output on CONV_M closes only while running (returns via TB4:10 to TB4 24 V 0 V bar)"
             if is_d06
             else "BELT_M closes this only while it runs, so the brake also grips when the belt command goes off"),
        ]
        if is_d06:
            rows.append(
                ("BRAKE3", "CONV_M:BRK_OUT_0V", "TB4", "TB4:0V_24V_COMB_BAR", release, "Dark Blue/White (Brake 24 V 0 V Return)",
                 "Brake 24 V 0 V Return (CONV_M:BRK_OUT_0V -> TB4 24 V 0 V Bar)",
                 "Completes the isolated 24 V SPR_BRK return loop from CONV_M:BRK_OUT_0V back to TB4 24 V 0 V comb bar (never tie to 48 V 0 V)")
            )
    status_rows = {
        "TEMP1": [
            ("TEMP", "TEMP1:SIG", "TB2", "MCU1:TEMP_IN", status, "White/Red (Heater Temperature)",
             "Rinse Heater Temperature", "MCU1 must switch the heater off if this reads open or shorted"),
            ("TEMP", "TEMP1:0V", "TB2", "MCU1:TEMP_0V", status, "White/Blue (Heater Temperature 0 V)",
             "Rinse Heater Temperature 0 V", "TEMP1 and TFUSE1 share no wire, so either still works if the other fails"),
        ],
        "FAN1": [
            ("TACH", f"PSU1:{logic_plus}", "TB2", "MCU1:TACH_24V", status, "White/Orange (Fan Speed +24 V)",
             f"+24 V for the Fan Speed Optocoupler (via F4 {f4_label})", "Powers only the optocoupler input, which keeps the MCU1 0 V apart from the fan's"),
            ("TACH", "FAN1:TACH", "TB2", "MCU1:TACH_IN", status, "White/Green (Fan Speed)",
             "Fan Speed Pulses", "Open-collector output. No pulses means the blower has stopped or this wire has come off"),
        ],
        "DP1": [
            ("CLOG", "DP1:NC_IN", "TB2", "MCU1:DP_0V", status, "White/Brown (Filter Pressure 0 V)",
             "Filter Pressure Switch 0 V", "Set the trip pressure on the bench, starting from a clean filter"),
            ("CLOG", "DP1:NC_OUT", "TB2", "MCU1:DP_IN", status, "White/Gray (Filter Pressure)",
             "Filter Pressure Switch", "The contact opens as the filter clogs, so a broken wire reads as a clogged filter too"),
        ],
        "LED1": [
            ("FAULT", "MCU1:LED_OUT", "TB2", "LED1:+5V", status, "White/Violet (Fault Light)",
             "Fault Light +5 V", "Drives the light only. Neither KCMD1 nor KCMD2 senses it, so a lit fault light cannot block a restart"),
            ("FAULT", "LED1:0V", "TB2", "MCU1:LED_0V", status, "White/Black (Fault Light 0 V)", "Fault Light 0 V", "Fault light return"),
        ],
        "DIAL1": [
            ("CMD", "MCU1:SPEED_TX", "TB2", f"{belt_name}:SPEED_IN", logic, "Slate/White (Belt Speed)",
             f"Isolated Optocoupled MCU1 -> {belt_name} Speed Signal Pair (non-safety)",
             f"A pulsed signal that sets the speed alone. {belt_name} runs only while its steady EN command is on too"),
            ("DIAL", "DIAL1:TOP", "TB2", "MCU1:DIAL_5V", signal, "Brown/Red (Dial 5 V)",
             "Walk Speed Dial 5 V", "Fit a 1.2 kOhm resistor in series at the dial"),
            ("DIAL", "DIAL1:WIPER", "TB2", "MCU1:DIAL_IN", signal, "Brown/White (Dial Wiper)",
             "Walk Speed Dial Wiper", "Reads about 0.5 to 4.5 V while all three wires are sound. Fit 470 kOhm from this input to 0 V, so a break reads outside that range"),
            ("DIAL", "DIAL1:BOTTOM", "TB2", "MCU1:DIAL_0V", signal, "Brown/Blue (Dial 0 V)",
             "Walk Speed Dial 0 V", "Fit a 1.2 kOhm resistor in series at the dial"),
        ],
    }
    rows += [row for part in reports for row in status_rows[part]]

    # Each relay's Y32 and complementary NC aux output drives an optocoupler at MCU1. They share one return.
    for relay, like, color in signals:
        name = relay[:-1]
        rows.append(
            (name, f"{relay}:Y32", "TB2", f"MCU1:{name}_IN", like, f"Gray/{color} ({relay} Status)", f"{relay} Status",
             f"On while {relay} is closed. This output is not a safety contact, and a broken wire reads as an open relay")
        )
    for relay, _like, color in signals:
        name = relay[:-1]
        nc_out = "52" if ((relay == "KSAFE1" and has_walk_key) or (relay == "KEST1" and is_d06)) else "42"
        rows.append(
            (name, f"{relay}:{nc_out}", "TB2", f"MCU1:{name}_NC_IN", signal, f"Gray/{color}/Black ({relay} NC Aux)",
             f"{relay} Complementary NC Status",
             f"On while {relay} is open. Must stay opposite {relay}:Y32; a broken or +24 V shorted wire disagrees and latches a fault")
        )
    if has_fold_switch:
        rows += [
            ("DECK", "STOW1:AUX_NC_OUT", "TB2", "MCU1:STOW_IN", {**signal, "termination": hinge["termination"]}, "Gray/Orange (Deck Signal)",
             "Deck Is Down", "The contact opens as the deck lifts, so a broken wire reads as a lifted deck"),
            ("DECK", "STOW1:AUX_NO_OUT", "TB2", "MCU1:STOW_UP_IN", {**signal, "termination": hinge["termination"]},
             "Gray/Violet (Deck Up Signal)", "Deck Is Up (Complementary NO)",
             "Closes as the deck lifts. Must stay opposite STOW1:AUX_NC_OUT; a broken or +24 V shorted wire disagrees and latches a fault"),
        ]
    for kcmd, net_edm, color in (("KCMD1", "EDM1", "Gray/Slate"), ("KCMD2", "EDM2", "Gray/Slate/Black")):
        rows.append(
            (net_edm, f"{kcmd}:34", "TB2", f"MCU1:{kcmd}_NO_IN", signal, f"{color} ({kcmd} EDM NO)",
             f"{kcmd} Forcibly-Guided NO EDM Readback",
             f"High while {kcmd} is energized. Mechanically linked to its NC start-loop contacts; if an NC contact welds shut, 33-34 cannot close and MCU1 latches LED1 within {SKEW_MS} ms")
        )
    returned = {**relay_signal, "circuit_max_current_a": 0.01 * (2 * len(signals) + 2 * has_fold_switch + 2)}
    rows.append(
        ("KEST", "MCU1:STAT_0V", "TB2", f"PSU1:{logic_zero}", returned, "Gray/Black (Status 0 V)",
         "0 V Return of the Status Optocouplers",
         "Joins the 24 V side only. Isolated from MCU1 5 V and 48 V conveyor return" if is_d06 else "Joins the 24 V side only. The MCU1 5 V side stays isolated from it")
    )
    if is_d06:
        # Keep all four D06 48 V DC conveyor terminals grouped contiguously behind a DIN partition plate at TB2:46-49.
        feed48 = {**belt, "fuse_id": "F11", "fuse_rating_a": 10.0, "termination": "1.5 mm^2 insulated ferrule"}
        rows += [
            ("PWR", "PSU1:+48V", "TB2", "KEST1:13", feed48, "Amber/Orange (+48 V Conveyor Bus)",
             "+48 V Main Conveyor Power Bus (via F11 10 A DIN fuse)",
             "Dedicated 48 V DC conveyor feeder into KEST1:13 behind DIN partition plate (strictly isolated from 24 V TB2:1-45)"),
            ("PWR", "TB4:0V_48V_RETURN", "TB2", "PSU1:0V_48V", feed48, "Blue/Orange (48 V 0 V Trunk)",
             "0 V 48 V Conveyor Return Trunk (isolated from 24 V 0 V bar)",
             "Dedicated 16 AWG 48 V return trunk from TB4:2 back to PSU1:0V_48V (never bridged to 24 V 0 V)"),
            ("EFEED1", "KEST1:14", "TB2", "KSAFE1:13", feed48, "Amber/Orange (+48 V Conveyor After KEST1)",
             "+48 V Conveyor Feed After KEST1 (via F11 10 A)",
             "Feeds KSAFE1:13 (48 V wash-mode conveyor pole only). Separate from 24 V bus"),
            ("EFEED2", "KEST1:14", "TB2", "KWALK1:13", feed48, "Amber/Sky (+48 V Walk Conveyor Feed)",
             "+48 V KWALK1 Conveyor Feed After KEST1 (via F11 10 A)",
             "48 V walk-mode feed to KWALK1:13 only; dead when KEST1 opens"),
        ]
    terminals = {tb["block_id"]: tb["terminals"] for tb in terminal_blocks}
    for net, start, block, end, like, color, label, note in rows:
        wire_id = f"W-{code}-{len(wiring_harness) + 1:02d}"
        block_id, _, position = block.partition(":")
        if position:
            terminals[block_id][int(position) - 1]["connected_wires"].append(wire_id)
        else:
            position = str(len(terminals[block_id]) + 1)
            terminals[block_id].append(
                {"terminal": f"{block_id}:{position}", "signal": label, "connected_wires": [wire_id]}
            )
        (from_component, from_terminal), (to_component, to_terminal) = start.split(":"), end.split(":")
        wiring_harness.append(
            _wire(
                wire_id=wire_id, net_id=f"NET-{code}-{net}",
                from_component=from_component, from_terminal=from_terminal,
                via_terminal_block=f"{block_id}:{position}",
                to_component=to_component, to_terminal=to_terminal,
                insulation_color=color, routing_note=note,
                **{k: like[k] for k in ("awg", "circuit_max_current_a", "fuse_id", "fuse_rating_a", "termination")},
            )
        )


def _mcu_gate(gate_id: str, wires: list[dict[str, Any]]) -> dict[str, Any]:
    """MCU1 may read a relay's status outputs (Y32 and NC aux). It must not be able to switch the relay.

    Optocouplers and load inputs leave paths of a few kOhm to the 24 V side, so only a direct connection counts.
    """
    relays = sorted({w["from_component"] for w in wires if w["from_terminal"] == "Y32"})
    shared = [w for w in wires if {w["from_component"], w["to_component"]} == {"MCU1", "PSU1"}]
    status = [w for w in wires if w["to_component"] == "MCU1" and w["from_terminal"] in ("Y32", "42", "52", "34")]
    signals = [w for w in wires if "MCU1" in (w["from_component"], w["to_component"]) and w not in shared]
    kest_24v = next(
        f"KEST1:{w['to_terminal']}"
        for w in wires
        if w["from_component"] == "PSU1" and w["from_terminal"] == "+24V" and w["to_component"] == "KEST1"
    )
    on, supplies, outputs = (
        "TB2:" + _terminal_ranges({int(w["via_terminal_block"][4:]) for w in group}).replace(" ", ", ") for group in (signals, shared, status)
    )
    names = " and ".join([", ".join(relays[:-1]), relays[-1]])
    return {
        "gate_id": gate_id,
        "title": "MCU1 Can Read the Relays but Not Switch Them",
        "instrument": "Multimeter continuity at TB2, TB3 and the relay terminals",
        "check_procedure": (
            f"With F4 removed (so the 24 V logic supply cannot bridge closed NC status contacts back to {kest_24v} through PSU1), "
            f"read each MCU1 signal terminal ({on}) against all of TB3, then against the safety contacts of {names}. "
            f"Leave out {supplies}, which belong to the 24 V supply. Re-seat F4 afterward."
        ),
        "pass_criterion": f"No direct connection (> 1 kOhm) anywhere. The Y32, NC aux and KCMD1/KCMD2 NO EDM status outputs reach MCU1 at {outputs} and go nowhere else.",
    }


def _pair_text(wires: list[dict[str, Any]], part: str, enter: str, leave: str) -> str:
    """Format the two terminals a contact or coil crosses, e.g. 'TB3:7-8' or 'TB3:8 to 15'."""
    tb_in = next(w["via_terminal_block"] for w in wires if (w["to_component"], w["to_terminal"]) == (part, enter))
    tb_out = next(w["via_terminal_block"] for w in wires if (w["from_component"], w["from_terminal"]) == (part, leave))
    blk, n_in = tb_in.split(":")
    n_out = tb_out.split(":")[1]
    return f"{blk}:{n_in}-{n_out}" if int(n_out) == int(n_in) + 1 else f"{blk}:{n_in} to {n_out}"


def _relay_gate(code: str, wires: list[dict[str, Any]]) -> dict[str, Any]:
    """The unpowered check of the added relay contacts and complementary NC aux contacts. It must pass before first power-up."""
    has_walk = code in ("D02", "D06")
    is_d06 = code == "D06"
    if is_d06:
        rst = (
            f"{_pair_text(wires, 'RST1', 'CH1_NO_IN', 'CH1_NO_OUT')} (KEST1) and "
            f"{_pair_text(wires, 'RST1', 'CH2_NO_IN', 'CH2_NO_OUT')} (KSAFE1)"
        )
    else:
        rst = _pair_text(wires, "RST1", "NO_IN", "NO_OUT")
    kcmd1 = _pair_text(wires, "KCMD1", "11", "12")
    kcmd2 = _pair_text(wires, "KCMD2", "11", "12")
    kcmd1_coil = _pair_text(wires, "KCMD1", "A1", "A2")
    kcmd2_coil = _pair_text(wires, "KCMD2", "A1", "A2")
    checks = [f"Press RST1 and let it go while reading {rst}."]
    passes = [
        "Both isolated RST1 NO blocks conduct only while pressed and remain isolated (> 1 MOhm) from each other."
        if is_d06
        else "RST1 conducts only while pressed."
    ]
    if has_walk:
        kcmd1 = f"{kcmd1} and {_pair_text(wires, 'KCMD1', '21', '22')}"
        kcmd2 = f"{kcmd2} and {_pair_text(wires, 'KCMD2', '21', '22')}"
        wkey_nc = f"{_pair_text(wires, 'WKEY1', 'CH1_NC_IN', 'CH1_NC_OUT')}, {_pair_text(wires, 'WKEY1', 'CH2_NC_IN', 'CH2_NC_OUT')}"
        wkey_no = f"{_pair_text(wires, 'WKEY1', 'CH1_NO_IN', 'CH1_NO_OUT')}, {_pair_text(wires, 'WKEY1', 'CH2_NO_IN', 'CH2_NO_OUT')}"
        checks.append(f"Insert and pull WKEY1 while reading its NC pairs ({wkey_nc}) and its NO pairs ({wkey_no}).")
        passes.append("Both NC pairs open and both NO pairs close with the key in, and the reverse with it out.")
    checks.append(
        f"Read the KCMD1 contacts at {kcmd1} and KCMD2 contacts at {kcmd2} (verifying each opens independently when its coil is energized on bench), "
        f"then their coils at {kcmd1_coil} and {kcmd2_coil} against TB3."
    )
    passes.append("Both KCMD1 and KCMD2 NC contacts are closed (< 1.0 Ohm) in series and isolated from both coils (> 1 MOhm).")
    aux_specs = [
        ("KEST1", "51" if is_d06 else "41", "52" if is_d06 else "42"),
        ("KSAFE1", "51" if has_walk else "41", "52" if has_walk else "42"),
    ]
    if has_walk:
        aux_specs.append(("KWALK1", "41", "42"))
    aux_pairs = ", ".join(f"{p} ({_pair_text(wires, p, e, l)})" for p, e, l in aux_specs)
    edm_pairs = f"KCMD1 ({_pair_text(wires, 'KCMD1', '33', '34')}), KCMD2 ({_pair_text(wires, 'KCMD2', '33', '34')})"
    checks.append(
        "With F4 temporarily removed (so PSU1:+24V and F5 cannot bridge the NC auxiliary or EDM supply terminals to the relay rails driving TB3), "
        f"read the complementary NC auxiliary contacts of {aux_pairs} and the forcibly-guided NO EDM contacts of {edm_pairs} unpowered and against TB3 "
        "(confirming each EDM NO pair closes < 1.0 Ohm when its coil is energized on bench), then re-seat F4."
    )
    passes.append(
        "Each relay NC auxiliary contact conducts (< 1.0 Ohm) while unpowered, each KCMD1/KCMD2 NO EDM contact reads open unpowered "
        "(> 1 kOhm landed at TB2, where optocouplers and the buck input return to 0 V; > 1 MOhm with its TB2 wires lifted) and closes (< 1.0 Ohm) when energized, "
        "and none has a direct connection to TB3 (> 1 kOhm landed at TB2; > 1 MOhm lifted)."
    )
    if has_walk:
        belt_name = "CONV_M" if is_d06 else "BELT_M"
        checks.append("Read the belt feed at TB4:1 against the brake feed at TB4:8.")
        passes.append(f"TB4:1 and TB4:8 are not bridged (> 1 kOhm), so {belt_name} cannot hold the brake open.")
        dial_w = next(w["via_terminal_block"] for w in wires if (w["from_component"], w["from_terminal"]) == ("DIAL1", "WIPER"))
        dial_0 = next(w["via_terminal_block"] for w in wires if (w["from_component"], w["from_terminal"]) == ("DIAL1", "BOTTOM"))
        checks.append(f"Turn DIAL1 from end to end while reading its wiper against its 0 V end ({dial_w}-{dial_0.split(':')[1]}).")
        passes.append("The dial reads from about 1.2 to 11.2 kOhm.")
    return {
        "gate_id": f"PPG-{code}-06",
        "title": f"Reset Button{', Walk Key' if has_walk else ''}, Series KCMD1/KCMD2 & NC Aux Contacts (Power OFF)",
        "instrument": "Multimeter continuity at TB2 and TB3",
        "check_procedure": " ".join(checks),
        "pass_criterion": " ".join(passes),
    }


def _fit_switches(machine_id: str, joint_id: str, pieces: tuple[int, ...], inside: str, angle: str = "30 x 30 x 5 mm and 22 mm long") -> str:
    """Bolt the switches for some of the machine's sprung pieces in place."""
    chosen = [deck_switches.PIECES[machine_id][n] for n in pieces]
    return (
        f"Bolt {4 * len(chosen)} aluminum angles, {angle}, {inside}, ledge on top, with two M5 bolts each ({joint_id} @ 4.5 N*m). "
        f"Screw a deck switch (OCC1) on each: {' and '.join(f'four for the {piece.name}' for piece in chosen)}."
    )


def _weld_tray(machine_id: str) -> str:
    """What to weld under the potty dock's tray, so that the grate's thin bars do not bend under a paw."""
    grate = GRATES[machine_id]
    cut_back = f" The front {grate.low_mm:g} mm of each is only 10 mm deep, to clear the wash bar." if grate.low_mm else ""
    return (
        f"Weld the 304 SS stiffeners under the tray ({machine_id}_dock_tray.dxf): 3 mm strips 19 mm deep along both sides and the rear, "
        f"a 14 x 9 mm bar between its window and the spray slot, and {grate.ribs} strips, 2 mm thick and {grate.rib_mm:g} mm deep, across "
        f"the window from front to back, {grate.window_mm[0] / (grate.ribs + 1):.0f} mm apart and level with the tray's top. "
        f"The {grate.ribs} strips hold up the grate's bars.{cut_back}"
    )


def _seat_piece(name: str) -> str:
    """A sprung piece may touch its four switches and nothing else."""
    return (
        f"Lower the {name} onto its four deck switches. Mark where their plungers touch, and drill a dimple 1.5 mm deep at each mark "
        f"to stop it sliding. Press each corner down by {deck_switches.OPENS_MM:g} mm: nothing but the switches may touch the {name}."
    )


def _set_switches(machine_id: str) -> str:
    """How little weight each corner may take before its switch opens."""
    weights = " and ".join(f"{piece.trip_kg:g} kg on each corner of the {piece.name}" for piece in deck_switches.PIECES[machine_id])
    return (
        f"Shim the deck switches until nothing rocks. With the deck clean and dry, stand {weights}, one corner at a time. Turn that "
        f"corner's spring until its switch just opens, after {deck_switches.OPENS_MM:g} mm of travel at most. It must close again "
        "when the weight comes off."
    )


PRESS_CORNERS = (
    "Before every test, press each corner of the deck down on its own: KSAFE1 has to drop each time. "
    "Nothing else finds a deck switch that sticks closed."
)


def _occupancy_check(machine_id: str, then: str, *, no_pair: str = "") -> str:
    pieces = " and the ".join(piece.name for piece in deck_switches.PIECES[machine_id])
    if machine_id == "d03":
        closed = (
            "With F4 temporarily removed for the TB2 STOW1 auxiliary checks, confirm < 1.0 Ohm at each NC pair and open at "
            f"STOW1:AUX_NO ({no_pair}: > 1 kOhm landed at TB2, where optocouplers and the buck input return to 0 V; "
            "> 1 MOhm with its TB2 wires lifted) with the deck empty and floor-latched."
        )
        end = ", one at a time, then re-seat F4."
    else:
        closed = "Confirm < 1.0 Ohm at each pair with the deck empty."
        end = ", one at a time."
    return (
        f"{closed} Then press each "
        f"corner of the {pieces} down on its own (OCC1, {deck_switches.switch_count(machine_id)} corners){then}{end}"
    )


def _linkage(
    *,
    linkage_id: str,
    net_id: str,
    from_component: str,
    to_component: str,
    mechanism: str,
    preload_or_clearance: str,
    tolerance_ref: str | None,
    fastener_ref: str | None,
    verification_note: str,
) -> dict[str, Any]:
    return {
        "linkage_id": linkage_id,
        "net_id": net_id,
        "from_component": from_component,
        "to_component": to_component,
        "mechanism": mechanism,
        "preload_or_clearance": preload_or_clearance,
        "tolerance_ref": tolerance_ref,
        "fastener_ref": fastener_ref,
        "verification_note": verification_note,
    }


def _joint_ref(joints_by_id: dict[str, dict[str, Any]], joint_id: str) -> dict[str, Any]:
    j = joints_by_id[joint_id]
    return {
        "joint_id": j["joint_id"],
        "fastener_callout": j["fastener_callout"],
        "qty": int(j["qty"]),
        "recommended_torque_nm": float(j["recommended_torque_nm"]),
        "location": j["location"],
    }


def _stack_ref(stacks_by_id: dict[str, dict[str, Any]], stack_id: str) -> dict[str, Any]:
    s = stacks_by_id[stack_id]
    return {
        "stack_id": s["stack_id"],
        "title": s["title"],
        "nominal_mm": float(s["nominal_mm"]),
        "wc_range_mm": list(s["wc_range_mm"]),
        "allowed_range_mm": list(s["allowed_range_mm"]),
    }


def _load_shared_context(repo_root: Path) -> dict[str, Any]:
    # validate_all_bench_packs strictly verifies profiles, sub-BOMs, safety-wiring & DXF packs in one pass
    packs_all = validate_all_bench_packs(repo_root)
    profiles = {
        mid: loads_strict_json(repo_root / "machines" / mid / "profile.json")
        for mid in BUILD_MANUAL_MACHINES
    }
    sub_boms = {
        mid: loads_strict_json(repo_root / "machines" / mid / "sub-bom.json")
        for mid in BUILD_MANUAL_MACHINES
    }
    safety_all = {
        mid: loads_strict_json(repo_root / "machines" / mid / "safety-wiring.json")
        for mid in BUILD_MANUAL_MACHINES
    }
    dxf_all = {
        mid: loads_strict_json(repo_root / "machines" / mid / "dxf-pack.json")
        for mid in RESIDENTIAL_MANUAL_MACHINES
    }
    printables = validate_tracked_printable_pack(repo_root)
    intake_templates: dict[str, dict[str, Any]] = {}
    for mid in RESIDENTIAL_MANUAL_MACHINES:
        expected = build_blank_intake_template(
            mid, repo_root, safety_all=safety_all, packs_all=packs_all
        )
        tpath = repo_root / "bench_logs" / f"{mid}_ctp_template.json"
        if not tpath.exists():
            raise SchemaValidationError(f"Missing {tpath}")
        actual = loads_strict_json(tpath)
        if actual != expected:
            raise SchemaValidationError(f"{tpath} drifted from canonical bench_intake template")
        grade_bench_record(actual, repo_root, canonical=expected)
        intake_templates[mid] = actual
    return {
        "profiles": profiles,
        "sub_boms": sub_boms,
        "safety_all": safety_all,
        "dxf_all": dxf_all,
        "packs_all": packs_all,
        "printables": printables,
        "intake_templates": intake_templates,
    }


def _build_d06_shop_checklist_data(safety: dict[str, Any]) -> list[dict[str, Any]]:
    """Commercial Tier C unmanned CTP-01..CTP-06 checklist derived from machines/d06/safety-wiring.json."""
    walk_est_mm = belts.brake_stop_mm(belts.D06_WALK_MPS, belts.D06_BRAKE_MPS2, RELAY_DROP_MS + BRAKE_GRIP_MS)
    commercial_metrics: dict[str, list[dict[str, Any]]] = {
        "CTP-01": [
            {"metric_id": "sto_drop_time_ms", "label": "KSAFE1 drop time under 5.0 kg pad or light-curtain trip", "kind": "max", "unit": "ms", "limit": 25.0},
            {"metric_id": "second_rst1_required", "label": "KSAFE1 stays at 0 V after tunnel clears until RST1 is pressed and let go", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "kcmd_single_bypass_rail_zero", "label": "Single welded KCMD1 or KCMD2 NC contact still blocks restart with command on", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "paired_status_fault_latches_off", "label": "Broken or +24 V shorted paired status wire latches LED1 and blocks washes within 50 ms", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "kcmd_edm_fault_latches_off", "label": "Blocked or shorted KCMD1/KCMD2 33-34 NO EDM readback latches LED1 and cuts loads within 50 ms", "kind": "bool_true", "unit": "bool", "limit": True},
        ],
        "CTP-02": [
            {"metric_id": "max_slat_gap_mm", "label": "Max conveyor slat gap passes 3.0 mm gauge", "kind": "max", "unit": "mm", "limit": 3.0},
            {"metric_id": "roller_apron_probe_blocked", "label": "Covered roller aprons block 12 mm probe spine at both conveyor ends", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "pull_cord_trips_kest1", "label": "Both tunnel-end PULL1 cords open KEST1 and stay latched until RST1", "kind": "bool_true", "unit": "bool", "limit": True},
        ],
        "CTP-03": [
            {"metric_id": "sto_stopping_distance_mm", "label": f"SPR_BRK conveyor stop from {belts.D06_WASH_MPS:g} m/s wash speed on mains/PULL1 cut", "kind": "max", "unit": "mm", "limit": belts.D06_WASH_STOP_LIMIT_MM},
            {"metric_id": "walk_key_stopping_distance_mm", "label": f"SPR_BRK conveyor stop from {belts.D06_WALK_MPS:g} m/s walk speed on WKEY1 pull (analytical ~{walk_est_mm:.1f} mm; unmeasured)", "kind": "max", "unit": "mm", "limit": belts.D06_WALK_STOP_LIMIT_MM},
            {"metric_id": "brake_grip_time_ms", "label": f"Optical-timer SPR_BRK shaft grip delay after 24 V drop (assumed <= {BRAKE_GRIP_MS} ms; unmeasured)", "kind": "max", "unit": "ms", "limit": float(BRAKE_GRIP_MS)},
            {"metric_id": "uv_shutter_close_time_ms", "label": "Optical-timer UV_SH opaque shutter full closure time on mains/OCC1 drop (assumed <= 120 ms; unmeasured)", "kind": "max", "unit": "ms", "limit": 120.0},
            {"metric_id": "rail_zero_until_reset", "label": "TB4 stays at 0 V after mains returns and after PULL1 release until RST1 is pressed and let go", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "walk_key_wash_rail_zero", "label": "Inserting WKEY1 holds KSAFE1 wash/macerator/UV-C rail (TB4:3-6) at 0 V", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "uv_shutter_fails_closed", "label": "UV_SH opaque shutter snaps fully closed on mains loss or OCC1 trip", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "dial_zero_required_walk", "label": "Inserting WKEY1 with DIAL1 turned up holds CONV_M at 0 V until DIAL1 returns to zero", "kind": "bool_true", "unit": "bool", "limit": True},
        ],
        "CTP-04": [
            {"metric_id": "thermal_cutoff_trip_c", "label": "Series mechanical TFUSE1 opens UVC_H heater branch by 40.0 C", "kind": "max", "unit": "C", "limit": 40.0},
            {"metric_id": "psu_bay_liquid_ingress_zero", "label": "Zero liquid ingress into IP65 electrical bay during commercial washdown test", "kind": "bool_true", "unit": "bool", "limit": True},
        ],
        "CTP-05": [
            {"metric_id": "inward_face_velocity_mps", "label": "Anemometer inward portal face velocity under 120 CFM commercial exhaust", "kind": "min", "unit": "m/s", "limit": 0.25},
            {"metric_id": "smoke_backflow_zero", "label": "120 CFM exhaust maintains inward smoke draw at tunnel portals", "kind": "bool_true", "unit": "bool", "limit": True},
            {"metric_id": "fan_tach_fault_blocks_wash", "label": "Stopped FAN1 tach lights LED1 and prevents new wash cycles", "kind": "bool_true", "unit": "bool", "limit": True},
        ],
        "CTP-06": [
            {"metric_id": "tilt_angle_deg", "label": "Tunnel tilt under 97.5 kg (1.5x 65 kg) static deck proof load on M12 concrete anchors", "kind": "max", "unit": "deg", "limit": 2.99},
        ],
    }
    out: list[dict[str, Any]] = []
    for proto in safety["ctp_traceability"]:
        tid = str(proto["test_id"])
        out.append(
            {
                "test_id": tid,
                "title": str(proto["title"]),
                "target_criteria": str(proto["target_criteria"]),
                "verified_components": list(proto["verified_components"]),
                "rig_fixtures": [],
                "fixture_blocker": "Commercial Tier C tunnel (940 mm wide, 97.5 kg proof load) exceeds the residential portable CTP rig; qualify with commercial concrete-anchored deadweights and calibrated bench gear.",
                "calibrated_instruments": _D06_CTP_INSTRUMENTS[tid],
                "metrics": commercial_metrics[tid],
                "hardware_status": "unmeasured",
            }
        )
    return out


def _build_shop_checklist_data(
    machine_id: str,
    intake_template: dict[str, Any],
) -> list[dict[str, Any]]:
    inst_map = {
        "d01": _D01_CTP_INSTRUMENTS,
        "d02": _D02_CTP_INSTRUMENTS,
        "d03": _D03_CTP_INSTRUMENTS,
        "d04": _D04_CTP_INSTRUMENTS,
        "d05": _D05_CTP_INSTRUMENTS,
    }[machine_id]
    out: list[dict[str, Any]] = []
    for proto in intake_template["protocols"]:
        tid = str(proto["test_id"])
        out.append(
            {
                "test_id": tid,
                "title": str(proto["title"]),
                "target_criteria": str(proto["target_criteria"]),
                "verified_components": list(proto["verified_components"]),
                **protocol_fixtures(machine_id, proto),
                "calibrated_instruments": inst_map[tid],
                "metrics": [
                    {
                        "metric_id": m["metric_id"],
                        "label": m["label"],
                        "kind": m["kind"],
                        "unit": m["unit"],
                        "limit": m["limit"],
                    }
                    for m in proto["metrics"]
                ],
                "hardware_status": "unmeasured",
            }
        )
    return out


def _build_d01_manual(ctx: dict[str, Any]) -> dict[str, Any]:
    pack = ctx["packs_all"]["d01"]
    safety = ctx["safety_all"]["d01"]
    dxf = ctx["dxf_all"]["d01"]
    sub_bom = ctx["sub_boms"]["d01"]
    printables = [p["part_name"] for p in ctx["printables"]["parts"] if p["machine_id"] == "d01"]
    intake = ctx["intake_templates"]["d01"]

    joints_by_id = {j["joint_id"]: j for j in pack["fastener_joints"]}
    stacks_by_id = {s["stack_id"]: s for s in pack["tolerance_stackups"]}

    terminal_blocks = [
        {
            "block_id": "TB1",
            "title": "Isolated Mains AC Input Strip (IP54 Barriered, Qualified Review Required)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "120 V AC GFCI-protected upstream only -> F1 5 A DIN fuse holder -> IEC Class II 240 W PSU",
            "color_code": "Gray / Barriered AC Cover",
            "terminals": [
                {"terminal": "TB1:1", "signal": "AC-L (via F1 5 A DIN fuse holder)", "connected_wires": ["W-D01-01"]},
                {"terminal": "TB1:2", "signal": "AC-N (return to GFCI cord)", "connected_wires": ["W-D01-02"]},
            ],
        },
        {
            "block_id": "TB2",
            "title": "24 V DC SELV Bus, 45 CFM Blower, Relay Supplies & Isolated 5 V LPS Logic (TB2:14 is live only while KEST1 is closed)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "24 V DC SELV (UL 62368-1 ES1, 10 A / 240 W max) + isolated < 100 VA UL Class 2 / LPS 5 V buck",
            "color_code": "Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS)",
            "terminals": [
                {"terminal": "TB2:1", "signal": "+24 V Main Power Bus (via F2 12 A DIN fuse)", "connected_wires": ["W-D01-03"]},
                {"terminal": "TB2:2", "signal": "0 V SELV Star-Point Bus (16 AWG trunk from TB4:0V bar)", "connected_wires": ["W-D01-04"]},
                {"terminal": "TB2:3", "signal": "+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)", "connected_wires": ["W-D01-05"]},
                {"terminal": "TB2:4", "signal": "0 V KSAFE1 Relay Coil Return A2", "connected_wires": ["W-D01-06"]},
                {"terminal": "TB2:5", "signal": "+24 V Continuous 45 CFM Rear Carbon Blower (via F3 3 A DIN fuse)", "connected_wires": ["W-D01-07"]},
                {"terminal": "TB2:6", "signal": "0 V Continuous Blower Return", "connected_wires": ["W-D01-08"]},
                {"terminal": "TB2:7", "signal": "+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)", "connected_wires": ["W-D01-20"]},
                {"terminal": "TB2:8", "signal": "0 V Isolated 5 V LPS Buck Return", "connected_wires": ["W-D01-21"]},
                {"terminal": "TB2:9", "signal": "Isolated Optocoupled MCU1 -> GATE_M EN Signal Pair (non-safety)", "connected_wires": ["W-D01-22"]},
            ],
        },
        {
            "block_id": "TB3",
            "title": "Safety Loop Strip (KSAFE1: OCC1 + KEST1 | KEST1: PAW1 + RST1)",
            "domain_id": "DOM-STO",
            "voltage_rating": "24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1)",
            "color_code": "Crimson / Safety Red",
            "terminals": [
                {"terminal": "TB3:1", "signal": "STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)", "connected_wires": ["W-D01-09"]},
                {"terminal": "TB3:2", "signal": "STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)", "connected_wires": ["W-D01-10"]},
                {"terminal": "TB3:3", "signal": "STO Ch1 Monitor Return (KEST1:24 -> KSAFE1:S12)", "connected_wires": ["W-D01-11"]},
                {"terminal": "TB3:4", "signal": "STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)", "connected_wires": ["W-D01-12"]},
                {"terminal": "TB3:5", "signal": "STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)", "connected_wires": ["W-D01-13"]},
                {"terminal": "TB3:6", "signal": "STO Ch2 Monitor Return (KEST1:34 -> KSAFE1:S22)", "connected_wires": ["W-D01-14"]},
            ],
        },
        {
            "block_id": "TB4",
            "title": "KSAFE1-Switched Rotary Drum & Isolated TFUSE1 Under-Dock Rinse Bus (DOM-ACT)",
            "domain_id": "DOM-ACT",
            "voltage_rating": "24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1 or PAW1 opens)",
            "color_code": "Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged)",
            "terminals": [
                {"terminal": "TB4:1", "signal": "Switched Rotary Drum Motor +24 V (via F6 5 A DIN fuse)", "connected_wires": ["W-D01-15"]},
                {"terminal": "TB4:2", "signal": "Rotary Drum Motor 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D01-16"]},
                {"terminal": "TB4:3", "signal": "Switched Rinse Feed Upstream of TFUSE1 ONLY (via F7 10 A DIN fuse)", "connected_wires": ["W-D01-17"]},
                {"terminal": "TB4:4", "signal": "Thermal-Gated Rinse Supply Strictly Downstream of TFUSE1:OUT", "connected_wires": ["W-D01-18"]},
                {"terminal": "TB4:5", "signal": "Under-Dock Rinse Heater/Valve 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D01-19"]},
            ],
        },
    ]

    wiring_harness = [
        _wire(wire_id="W-D01-01", net_id="NET-D01-PWR", from_component="AC_GFCI", from_terminal="L", via_terminal_block="TB1:1", to_component="PSU1", to_terminal="AC_L", awg=16, circuit_max_current_a=2.20, fuse_id="F1", fuse_rating_a=5.0, insulation_color="Black (AC Hot)", termination="Insulated bootlace ferrule", routing_note="Barriered AC channel in rear IP54 bay; qualified review required"),
        _wire(wire_id="W-D01-02", net_id="NET-D01-PWR", from_component="PSU1", from_terminal="AC_N", via_terminal_block="TB1:2", to_component="AC_GFCI", to_terminal="N", awg=16, circuit_max_current_a=2.20, fuse_id="F1", fuse_rating_a=5.0, insulation_color="White (AC Neutral)", termination="Insulated bootlace ferrule", routing_note="Paired in strain-relieved rear bulkhead grommet"),
        _wire(wire_id="W-D01-03", net_id="NET-D01-PWR", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:1", to_component="KEST1", to_terminal="13", awg=16, circuit_max_current_a=8.00, fuse_id="F2", fuse_rating_a=12.0, insulation_color="Amber (+24 V SELV)", termination="Bootlace ferrule", routing_note="240 W SELV main feed via F2 12 A DIN fuse into KEST1, which carries every actuator. KEST1:13/14 needs two series contacts rated >= 10 A at 24 V DC"),
        _wire(wire_id="W-D01-04", net_id="NET-D01-PWR", from_component="TB4", from_terminal="0V_BAR", via_terminal_block="TB2:2", to_component="PSU1", to_terminal="0V", awg=16, circuit_max_current_a=8.00, fuse_id="F2", fuse_rating_a=12.0, insulation_color="Dark Blue (0 V SELV)", termination="Bootlace ferrule", routing_note="Star-point 0 V trunk from TB4 bridged comb bar back to PSU1 0 V"),
        _wire(wire_id="W-D01-05", net_id="NET-D01-PWR", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:3", to_component="KSAFE1", to_terminal="A1", awg=20, circuit_max_current_a=0.30, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Amber/White (+24 V Coil)", termination="Bootlace ferrule", routing_note="Dedicated KSAFE1 A1 relay coil power via F5 1 A DIN fuse (separate from S11/S21)"),
        _wire(wire_id="W-D01-06", net_id="NET-D01-PWR", from_component="KSAFE1", from_terminal="A2", via_terminal_block="TB2:4", to_component="PSU1", to_terminal="0V", awg=20, circuit_max_current_a=0.30, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Blue/White (0 V Coil)", termination="Bootlace ferrule", routing_note="Dedicated KSAFE1 A2 relay coil return"),
        _wire(wire_id="W-D01-07", net_id="NET-D01-FAN", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:5", to_component="FAN1", to_terminal="+24V", awg=18, circuit_max_current_a=1.00, fuse_id="F3", fuse_rating_a=3.0, insulation_color="Green (+24 V Odor Rail)", termination="Bootlace ferrule + IP65 plug", routing_note="Unswitched continuous 45 CFM rear carbon plenum blower feed (22 W)"),
        _wire(wire_id="W-D01-08", net_id="NET-D01-FAN", from_component="FAN1", from_terminal="0V", via_terminal_block="TB2:6", to_component="PSU1", to_terminal="0V", awg=18, circuit_max_current_a=1.00, fuse_id="F3", fuse_rating_a=3.0, insulation_color="Green/Black (0 V Odor)", termination="Bootlace ferrule + IP65 plug", routing_note="Continuous 45 CFM blower return"),
        _wire(wire_id="W-D01-09", net_id="NET-D01-OCC", from_component="KSAFE1", from_terminal="S11", via_terminal_block="TB3:1", to_component="OCC1", to_terminal="CH1_NC_IN", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red (STO Ch1)", termination="Bootlace ferrule + IP67 M8", routing_note="Dual-channel STO Ch1 pulse out to 4x NC deck occupancy pad switches"),
        _wire(wire_id="W-D01-10", net_id="NET-D01-OCC", from_component="OCC1", from_terminal="CH1_NC_OUT", via_terminal_block="TB3:2", to_component="KEST1", to_terminal="23", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Orange (STO Ch1 Mid)", termination="Bootlace ferrule", routing_note="Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open"),
        _wire(wire_id="W-D01-11", net_id="NET-D01-EFEED1", from_component="KEST1", from_terminal="24", via_terminal_block="TB3:3", to_component="KSAFE1", to_terminal="S12", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/White (STO Ch1 Ret)", termination="Bootlace ferrule", routing_note="STO Ch1 monitor return strictly to KSAFE1:S12 (zero MCU1 tap)"),
        _wire(wire_id="W-D01-12", net_id="NET-D01-OCC", from_component="KSAFE1", from_terminal="S21", via_terminal_block="TB3:4", to_component="OCC1", to_terminal="CH2_NC_IN", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Black (STO Ch2)", termination="Bootlace ferrule + IP67 M8", routing_note="Independent STO Ch2 pulse out to redundant OCC1 Ch2 NC switch bank"),
        _wire(wire_id="W-D01-13", net_id="NET-D01-OCC", from_component="OCC1", from_terminal="CH2_NC_OUT", via_terminal_block="TB3:5", to_component="KEST1", to_terminal="33", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Yellow (STO Ch2 Mid)", termination="Bootlace ferrule", routing_note="Series Ch2 link from OCC1 Ch2 into a second KEST1 NO contact"),
        _wire(wire_id="W-D01-14", net_id="NET-D01-EFEED1", from_component="KEST1", from_terminal="34", via_terminal_block="TB3:6", to_component="KSAFE1", to_terminal="S22", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Blue (STO Ch2 Ret)", termination="Bootlace ferrule", routing_note="STO Ch2 cross-fault monitored return to KSAFE1:S22"),
        _wire(wire_id="W-D01-15", net_id="NET-D01-ACT1", from_component="KSAFE1", from_terminal="14", via_terminal_block="TB4:1", to_component="GATE_M", to_terminal="+24V", awg=18, circuit_max_current_a=1.80, fuse_id="F6", fuse_rating_a=5.0, insulation_color="Sky Blue (Switched Gate)", termination="Bootlace ferrule + IP65 plug", routing_note="STO-gated 24 V rotary odor-drum planetary gearmotor feed (38 W peak)"),
        _wire(wire_id="W-D01-16", net_id="NET-D01-ACT1", from_component="GATE_M", from_terminal="0V", via_terminal_block="TB4:2", to_component="TB4", to_terminal="0V_BAR", awg=18, circuit_max_current_a=1.80, fuse_id="F6", fuse_rating_a=5.0, insulation_color="Dark Blue (0 V Gate)", termination="Bootlace ferrule", routing_note="Rotary drum gearmotor 0 V return to TB4 bridged 0 V comb bar"),
        _wire(wire_id="W-D01-17", net_id="NET-D01-THERM", from_component="KSAFE1", from_terminal="24", via_terminal_block="TB4:3", to_component="TFUSE1", to_terminal="IN", awg=16, circuit_max_current_a=6.60, fuse_id="F7", fuse_rating_a=10.0, insulation_color="Red/Sky (Switched Rinse Pre-TFUSE)", termination="High-temp PTFE crimp ferrule", routing_note="Upstream of 40 C mechanical bimetallic TFUSE1 ONLY (disjoint from TB4:4)"),
        _wire(wire_id="W-D01-18", net_id="NET-D01-ACT2", from_component="TFUSE1", from_terminal="OUT", via_terminal_block="TB4:4", to_component="WASH_V", to_terminal="+24V", awg=16, circuit_max_current_a=6.60, fuse_id="F7", fuse_rating_a=10.0, insulation_color="Orange (Thermal-Protected Rinse)", termination="High-temp PTFE crimp + IP67 plug", routing_note="Strictly downstream of TFUSE1:OUT on isolated TB4:4 feeding 155 W rinse valve/heater"),
        _wire(wire_id="W-D01-19", net_id="NET-D01-ACT2", from_component="WASH_V", from_terminal="0V", via_terminal_block="TB4:5", to_component="TB4", to_terminal="0V_BAR", awg=16, circuit_max_current_a=6.60, fuse_id="F7", fuse_rating_a=10.0, insulation_color="Dark Blue (0 V Rinse)", termination="High-temp PTFE crimp ferrule", routing_note="Under-dock rinse 0 V return to TB4 bridged 0 V comb bar"),
        _wire(wire_id="W-D01-20", net_id="NET-D01-CMD", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:7", to_component="MCU1", to_terminal="5V_BUCK_IN", awg=22, circuit_max_current_a=0.25, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Gray (+24V->5V LPS Buck)", termination="Bootlace ferrule", routing_note="Isolated < 100 VA UL Class 2 / LPS buck feed powering non-safety MCU1"),
        _wire(wire_id="W-D01-21", net_id="NET-D01-CMD", from_component="MCU1", from_terminal="5V_BUCK_0V", via_terminal_block="TB2:8", to_component="PSU1", to_terminal="0V", awg=22, circuit_max_current_a=0.25, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Gray/Black (0 V LPS Buck)", termination="Bootlace ferrule", routing_note="Isolated 5 V LPS buck return"),
        _wire(wire_id="W-D01-22", net_id="NET-D01-CMD", from_component="MCU1", from_terminal="OPTO_TX", via_terminal_block="TB2:9", to_component="GATE_M", to_terminal="EN", awg=22, circuit_max_current_a=0.05, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Violet/White (Opto Non-Safety)", termination="Shielded twisted pair + ferrule", routing_note="Optocoupled non-safety phase enable to GATE_M; zero KSAFE1/TB3 access"),
    ]

    _add_relay_wires(
        "D01", terminal_blocks, wiring_harness, estop_id="PAW1", more_commands=("WASH_V",), reports=("TEMP1", "FAN1", "LED1")
    )

    mechanical_linkages = [
        _linkage(
            linkage_id="LK-D01-01",
            net_id="NET-D01-PASS",
            from_component="GATE_M",
            to_component="SPR_BRK",
            mechanism="Dual stainless torsion return springs on rear rotary odor drum snapping flush against 6 mm Shore-50A EPDM gasket when GATE_M de-energizes",
            preload_or_clearance="2.20 mm nominal EPDM compression (1.45..2.95 mm WC); <= 0.50 s fail-closed return on AC mains loss",
            tolerance_ref="TS-D01-03",
            fastener_ref="FJ-D01-04",
            verification_note="Pull AC plug with drum held open at 90 deg; verify drum snaps sealed <= 0.50 s and grips paper feeler uniformly (CTP-03).",
        ),
        _linkage(
            linkage_id="LK-D01-02",
            net_id="NET-D01-PASS",
            from_component="GATE_M",
            to_component="SPR_BRK",
            mechanism="Passive magnetic eddy drag caliper, bolted to a belt side plate, on front Ø68 mm aluminum slat-mill drum roller bringing unloaded coasting slats smoothly to rest",
            preload_or_clearance="0.000..+0.036 mm H7 6202-2RS bearing slip fit; 1.6 m/s unloaded deck coasts to 0.0 m/s <= 0.50 s with zero drive motor",
            tolerance_ref="TS-D01-02",
            fastener_ref="FJ-D01-03",
            verification_note="Spin dog-paced deck by hand to 1.6 m/s and verify smooth, quiet coast stop <= 0.50 s without jerky brake lockup.",
        ),
        _linkage(
            linkage_id="LK-D01-03",
            net_id="NET-D01-PASS",
            from_component="SPR_BRK",
            to_component="SPR_BRK",
            mechanism="Rev C twin curved under-slat POM-C glide rails (Y=+/-93.35 mm, 186.7 mm clear span) + modular slat-end shroud clips (d01_slat_end_shroud_clip)",
            preload_or_clearance="<= 3.50 mm nominal / <= 3.95 mm WC inter-slat gap; reduces 45 kg 2g slat bending SF from 0.82x to 4.11x",
            tolerance_ref="TS-D01-01",
            fastener_ref="FJ-D01-02",
            verification_note="Verify 4.0 mm paw-pinch no-go blade is rejected across all 42 continuous-loop slats and rails clear belt return slats by > 30 mm (CTP-02).",
        ),
        _linkage(
            linkage_id="LK-D01-04",
            net_id="NET-D01-PASS",
            from_component="SPR_BRK",
            to_component="SPR_BRK",
            mechanism="Twin 15 N calibrated magnetic breakaway side-rail tether clips (d01_tether_breakaway_clip_15n) + rear wall anti-tip tether bracket",
            preload_or_clearance="50.0 mm nominal residential doorway pass-through margin (W=700 mm <= 760 mm); 3.24x freestanding lateral tip SF",
            tolerance_ref="TS-D01-06",
            fastener_ref="FJ-D01-05",
            verification_note="Pull-test magnetic tether clip release near ~15 N assumption and confirm rear wall anti-tip bracket torque at 6.0 N*m.",
        ),
    ]

    pre_power_safety_gates = [
        {
            "gate_id": "PPG-D01-01",
            "title": "AC Mains Isolation & IP54 Barrier Verification (Unplugged)",
            "instrument": "True-RMS multimeter (continuity & Megaohm range)",
            "check_procedure": "With GFCI cord unplugged, verify clear polycarbonate barrier over TB1 and measure > 10 MOhm between TB1 AC pins and TB2/TB3/TB4 24 V SELV rails.",
            "pass_criterion": "Open circuit (> 10 MOhm) between 120 V AC mains and all 24 V SELV chassis/deck circuits.",
        },
        _mcu_gate("PPG-D01-02", wiring_harness),
        {
            "gate_id": "PPG-D01-03",
            "title": "Dual-Channel OCC1 and PAW1 Open-on-Trip Check",
            "instrument": (
                "Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, "
                f"and for PAW1 at {_pair_text(wiring_harness, 'PAW1', 'CH1_NC_IN', 'CH1_NC_OUT')} "
                f"and {_pair_text(wiring_harness, 'PAW1', 'CH2_NC_IN', 'CH2_NC_OUT')}"
            ),
            "check_procedure": _occupancy_check("d01", ", and trigger the apron and the E-stop (PAW1)"),
            "pass_criterion": "Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm).",
        },
        {
            "gate_id": "PPG-D01-04",
            "title": "Isolated TB4:3/4 40 C Mechanical TFUSE1 Series Proof",
            "instrument": "Multimeter continuity across TB4:3 (W-D01-17) vs TB4:4 (W-D01-18 -> WASH_V:+24V)",
            "check_procedure": "Lift TFUSE1:OUT spade terminal and verify infinite resistance (OL) between TB4:3 and TB4:4/WASH_V:+24V (zero bridge jumper).",
            "pass_criterion": "Disconnecting TFUSE1 completely isolates WASH_V heater/valve supply.",
        },
        {
            "gate_id": "PPG-D01-05",
            "title": "Branch Fuse Rating & Polarity Pre-Energization Audit",
            "instrument": "Visual inspection + multimeter ohm check across TB2/TB4",
            "check_procedure": "Verify F1=5A, F2=12A, F3=3A, F4=0.5A, F5=1A, F6=5A, F7=10A seated and > 100 Ohm between +24 V and 0 V rails.",
            "pass_criterion": "All 7 branch fuses match schedule and zero short-circuit on +24 V SELV or DOM-ACT buses.",
        },
        _relay_gate("D01", wiring_harness),
    ]

    assembly_stages = [
        {
            "stage_num": 1,
            "stage_id": "STG-D01-01",
            "title": "3030 Base Frame, Side Chassis Rail Plates & Deck Switches",
            "dxf_plates": ["d01_chassis_side_rail_plate"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D01-01"), _joint_ref(joints_by_id, "FJ-D01-06")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D01-06")],
            "instructions": [
                "Inspect both 6 mm 6061-T6 side chassis plates (d01_chassis_side_rail_plate.dxf) for the Ø35 mm H7 rotary-drum bore, the rear drawer cutout and four pairs of Ø5.5 mm holes.",
                "Bolt side rails to 3030 base extrusions, front ramp, and stationary tether arch via FJ-D01-01 (16x M6x16 @ 8.0 N*m) verifying overall width <= 700 mm (50 mm doorway margin, TS-D01-06).",
                _fit_switches("d01", "FJ-D01-06", (0, 1), "inside the side chassis plates at those holes"),
            ],
        },
        {
            "stage_num": 2,
            "stage_id": "STG-D01-02",
            "title": "Belt on Its Own Side Plates: 6202-2RS Drum Rollers, Glide Rails, Magnetic Drag Brake & 42 Walking Slats",
            "dxf_plates": ["d01_belt_side_plate", "d01_tpe_birch_slat_core"],
            "printable_parts": ["d01_slat_end_shroud_clip"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D01-02"), _joint_ref(joints_by_id, "FJ-D01-03")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D01-02"), _stack_ref(stacks_by_id, "TS-D01-01")],
            "instructions": [
                "Slip-fit 6202-2RS sealed bearings into the unilateral H7 Ø35 mm bores of both belt side plates (d01_belt_side_plate.dxf, 772.0 mm apart; 0.000..+0.036 mm WC fit, TS-D01-02) and secure retainers via FJ-D01-03 @ 9.0 N*m.",
                "Join the two plates with the transverse tie-bars (X=-125, +535, Z=184 mm). Fit the front riser pedestals, twin curved POM-C glide rails (Y=+/-93.35 mm, 186.7 mm span), 8 mm POM-C side tracks, both roller hoods and 6x d01_slat_end_shroud_clip units. The tie-bars, pedestals and rails use FJ-D01-02 @ 8.0 N*m.",
                "Mount front/rear Ø68 mm passive aluminum drum rollers with the passive magnetic drag brake caliper on the front roller (LK-D01-02; zero belt drive motor).",
                "Assemble 42 marine-sealed birch core slats (d01_tpe_birch_slat_core.dxf + 2 mm vulcanized TPE tread) into the endless belt loop on 42.0 mm pitch and verify <= 3.50 mm nominal / <= 3.95 mm WC anti-claw gap (TS-D01-01; LK-D01-03).",
                _seat_piece("belt"),
            ],
        },
        {
            "stage_num": 3,
            "stage_id": "STG-D01-03",
            "title": "Rear Sloped Sump Funnel, Spring-Closed Rotary Drum & Twist-Bagger Drawer",
            "dxf_plates": ["d01_rear_sump_funnel_blank", "d01_dock_tray", "d01_rear_potty_relief_grate"],
            "printable_parts": ["d01_twist_bagger_funnel_collar"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D01-04")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D01-03"), _stack_ref(stacks_by_id, "TS-D01-05")],
            "instructions": [
                "Seat the 2 mm 304 SS rear sump funnel (d01_rear_sump_funnel_blank.dxf) and bolt d01_twist_bagger_funnel_collar beneath the rotary drum drop chute.",
                "Mount GATE_M 24 V planetary gearmotor and dual torsion return springs (SPR_BRK) via FJ-D01-04 @ 4.8 N*m, adjusting the 6 mm EPDM perimeter seal to 2.20 mm compression (TS-D01-03; LK-D01-01).",
                "Install the 80 mm slide-out twist-bagger + urine bottle drawer in the 84 mm chassis bay (4.0 mm nominal clearance, TS-D01-05) and the under-dock rinse bar with thermally bonded 40 C TFUSE1.",
                _weld_tray("d01"),
                "Lay the 3 mm 304 SS relief grate (d01_rear_potty_relief_grate.dxf) on four dowels in the tray. Together they are the potty dock.",
                _seat_piece("potty dock"),
            ],
        },
        {
            "stage_num": 4,
            "stage_id": "STG-D01-04",
            "title": "Rear 45 CFM Carbon Plenum Baffle, Ø168 mm Radial Impeller & 1.2 kg Carbon Bed",
            "dxf_plates": ["d01_carbon_plenum_baffle"],
            "printable_parts": ["d01_45cfm_radial_impeller_168mm"],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D01-04")],
            "instructions": [
                "Fasten d01_carbon_plenum_baffle.dxf (Ø180 mm central intake port) to the rear carbon plenum bulkhead with closed-cell EPDM perimeter gasket.",
                "Mount the balanced PETG-CF d01_45cfm_radial_impeller_168mm onto the 24 V brushless blower shaft and spin by hand to verify 6.00 mm radial tip clearance (5.10..6.90 mm WC, TS-D01-04).",
                "Insert the 1.2 kg replaceable pelletized carbon bed cartridge (300 x 240 x 42 mm, 0.142 s EBCT, 0.306 m/s inward capture velocity).",
            ],
        },
        {
            "stage_num": 5,
            "stage_id": "STG-D01-05",
            "title": "600 mm Polycarbonate Splash Shields, 15 N Breakaway Clips & Wall Anti-Tip Tether",
            "dxf_plates": ["d01_rear_splash_guard_panel"],
            "printable_parts": ["d01_tether_breakaway_clip_15n"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D01-05")],
            "tolerance_checks": [],
            "instructions": [
                "Bolt both removable 600 mm polycarbonate side splash shields (d01_rear_splash_guard_panel.dxf) and rear splash panel with EPDM washers via FJ-D01-05 @ 6.0 N*m.",
                "Mount twin d01_tether_breakaway_clip_15n assemblies onto the side guide rails and verify ~15 N breakaway pull release (LK-D01-04).",
                "Anchor rear wall anti-tip tether bracket before any 67.5 kg CTP-06 deadweight proof testing.",
            ],
        },
        {
            "stage_num": 6,
            "stage_id": "STG-D01-06",
            "title": f"IP54 DIN Rail Enclosure (TB1-TB4), 240 W SELV PSU & {len(wiring_harness)}-Wire Harness",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Mount rear IP54 electrical enclosure above the rear dock splash plane with TB1 (barriered AC), TB2 (24 V SELV/LPS), TB3 (red STO), TB4 (sky-blue DOM-ACT), IEC Class II 24 V 10 A PSU, KEST1, KSAFE1, KCMD1 and KCMD2. Mount RST1 where the whole deck is in view, with LED1 beside it.",
                "Wire the eight deck switches in series: one contact of each between TB3:1 and TB3:2, the other between TB3:4 and TB3:5.",
                _set_switches("d01"),
                f"Terminate all {len(wiring_harness)} UL 1015/2464 wires (W-D01-01..{wiring_harness[-1]['wire_id']}) with ferrules and perform 20 N tug tests, keeping every TB3 safety loop isolated from MCU1 (TB2:{_mcu_terminals(wiring_harness)}) and TFUSE1 isolated across TB4:3/4.",
                "Verify zero jumper bridge between TB4:3 (pre-TFUSE1) and TB4:4 (post-TFUSE1 -> WASH_V).",
            ],
        },
        {
            "stage_num": 7,
            "stage_id": "STG-D01-07",
            "title": "Pre-Power Multimeter Gates (PPG-D01-01..06) & Unmanned CTP-01..CTP-06",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "With AC cord unplugged, pass all 6 Pre-Power Multimeter Safety Gates (PPG-D01-01 through PPG-D01-06).",
                "Energize via GFCI outlet only after qualified owner review; confirm 24.0 V on TB2:1 and 0.0 V on TB4 until RST1 is pressed and let go, then 0.0 V on TB4 whenever 5.0 kg ballast sits on deck OR PAW1/E-stop trips.",
                PRESS_CORNERS,
                "Execute unmanned CTP-01 through CTP-06 using docs/D01_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).",
            ],
        },
    ]

    return {
        "schema": BUILD_MANUAL_SCHEMA,
        "schema_version": 1,
        "machine_id": "d01",
        "code": "D01",
        "display_name": pack["display_name"],
        "cad_revision": pack["cad_revision"],
        "power_architecture": "120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 10 A (240 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel OCC1 Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1 + Passive SPR_BRK",
        "mains_safety_warning": "QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All walking-deck and rear-dock circuits operate strictly at <= 24 V DC SELV.",
        "diagram_svg_path": "docs/manuals/d01_harness_diagram.svg",
        "manual_md_path": "docs/D01_BUILD_AND_WIRING_MANUAL.md",
        "shop_checklist_md_path": "docs/D01_SHOP_CHECKLIST.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "source_artifacts": {
            "sub_bom": "machines/d01/sub-bom.json",
            "safety_wiring": "machines/d01/safety-wiring.json",
            "dxf_pack": "machines/d01/dxf-pack.json",
            "bench_pack": "machines/d01/bench-prototype-pack.json",
            "printable_stl_pack": "machines/printable-stl-pack.json",
            "ctp_template": "bench_logs/d01_ctp_template.json",
            "dxf_plate_ids": [p["plate_id"] for p in dxf["plates"]],
            "printable_part_names": printables,
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "safety_net_count": len(safety["nets"]),
        },
        "electrical_wire_count": len(wiring_harness),
        "terminal_blocks": terminal_blocks,
        "wiring_harness": wiring_harness,
        "mechanical_linkages": mechanical_linkages,
        "pre_power_safety_gates": pre_power_safety_gates,
        "assembly_stages": assembly_stages,
        "shop_checklist": _build_shop_checklist_data("d01", intake),
    }


def _build_d02_manual(ctx: dict[str, Any]) -> dict[str, Any]:
    pack = ctx["packs_all"]["d02"]
    safety = ctx["safety_all"]["d02"]
    dxf = ctx["dxf_all"]["d02"]
    sub_bom = ctx["sub_boms"]["d02"]
    printables = [p["part_name"] for p in ctx["printables"]["parts"] if p["machine_id"] == "d02"]
    intake = ctx["intake_templates"]["d02"]

    joints_by_id = {j["joint_id"]: j for j in pack["fastener_joints"]}
    stacks_by_id = {s["stack_id"]: s for s in pack["tolerance_stackups"]}

    terminal_blocks = [
        {
            "block_id": "TB1",
            "title": "Isolated Mains AC Input Strip (IP54 Barriered, Qualified Review Required)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "120 V AC GFCI-protected upstream only -> F1 5 A DIN fuse holder -> IEC Class II PSU",
            "color_code": "Gray / Barriered AC Cover",
            "terminals": [
                {"terminal": "TB1:1", "signal": "AC-L (via F1 5 A DIN fuse holder)", "connected_wires": ["W-D02-01"]},
                {"terminal": "TB1:2", "signal": "AC-N (return to GFCI cord)", "connected_wires": ["W-D02-02"]},
            ],
        },
        {
            "block_id": "TB2",
            "title": "24 V DC SELV Bus, Odor Rail, Relay Supplies & Isolated 5 V LPS Logic (TB2:14, 17 and 18 are live only while KEST1 is closed)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "24 V DC SELV (UL 62368-1 ES1, 12 A max) + isolated < 100 VA UL Class 2 / LPS 5 V buck feed",
            "color_code": "Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS)",
            "terminals": [
                {"terminal": "TB2:1", "signal": "+24 V Main Power Bus (via F2 15 A DIN fuse)", "connected_wires": ["W-D02-03"]},
                {"terminal": "TB2:2", "signal": "0 V SELV Star-Point Bus (14 AWG trunk from TB4:0V bar)", "connected_wires": ["W-D02-04"]},
                {"terminal": "TB2:3", "signal": "+24 V Continuous Odor Fan (via F3 3 A DIN fuse)", "connected_wires": ["W-D02-07"]},
                {"terminal": "TB2:4", "signal": "0 V Odor Fan Return", "connected_wires": ["W-D02-08"]},
                {"terminal": "TB2:5", "signal": "+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)", "connected_wires": ["W-D02-05"]},
                {"terminal": "TB2:6", "signal": "0 V KSAFE1 Relay Coil Return A2", "connected_wires": ["W-D02-06"]},
                {"terminal": "TB2:7", "signal": "+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)", "connected_wires": ["W-D02-22"]},
                {"terminal": "TB2:8", "signal": "0 V Isolated 5 V LPS Buck Return", "connected_wires": ["W-D02-23"]},
                {"terminal": "TB2:9", "signal": "Isolated Optocoupled MCU1 -> BELT_M EN Signal Pair (non-safety)", "connected_wires": ["W-D02-24"]},
            ],
        },
        {
            "block_id": "TB3",
            "title": "Safety Loop Strip (KSAFE1: OCC1 + KEST1 + WKEY1 | KEST1: PAW1 + RST1 | KWALK1: WKEY1)",
            "domain_id": "DOM-STO",
            "voltage_rating": "24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1)",
            "color_code": "Crimson / Safety Red",
            "terminals": [
                {"terminal": "TB3:1", "signal": "STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)", "connected_wires": ["W-D02-09"]},
                {"terminal": "TB3:2", "signal": "STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)", "connected_wires": ["W-D02-10"]},
                {"terminal": "TB3:3", "signal": "STO Ch1 Monitor Return (WKEY1:CH1_NC_OUT -> KSAFE1:S12)", "connected_wires": ["W-D02-11"]},
                {"terminal": "TB3:4", "signal": "STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)", "connected_wires": ["W-D02-12"]},
                {"terminal": "TB3:5", "signal": "STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)", "connected_wires": ["W-D02-13"]},
                {"terminal": "TB3:6", "signal": "STO Ch2 Monitor Return (WKEY1:CH2_NC_OUT -> KSAFE1:S22)", "connected_wires": ["W-D02-14"]},
            ],
        },
        {
            "block_id": "TB4",
            "title": "KSAFE1-Switched Actuator & Separate TFUSE1-Protected Washdown Bus (DOM-ACT)",
            "domain_id": "DOM-ACT",
            "voltage_rating": "24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1 or PAW1 opens, or while WKEY1 is in). TB4:1 and TB4:8 are also live while KWALK1 is closed",
            "color_code": "Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged)",
            "terminals": [
                {"terminal": "TB4:1", "signal": "Switched Belt +24 V (via F6 10 A DIN fuse)", "connected_wires": ["W-D02-15"]},
                {"terminal": "TB4:2", "signal": "Belt 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D02-16"]},
                {"terminal": "TB4:3", "signal": "Switched Scraper +24 V (via F7 5 A DIN fuse)", "connected_wires": ["W-D02-17"]},
                {"terminal": "TB4:4", "signal": "Scraper 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D02-18"]},
                {"terminal": "TB4:5", "signal": "Switched Wash Feed Upstream of TFUSE1 ONLY (via F8 10 A DIN fuse)", "connected_wires": ["W-D02-19"]},
                {"terminal": "TB4:6", "signal": "Thermal-Gated Wash Supply Strictly Downstream of TFUSE1:OUT", "connected_wires": ["W-D02-20"]},
                {"terminal": "TB4:7", "signal": "Wash Heater/Solenoid 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D02-21"]},
            ],
        },
    ]

    wiring_harness = [
        _wire(
            wire_id="W-D02-01",
            net_id="NET-D02-PWR",
            from_component="AC_GFCI",
            from_terminal="L",
            via_terminal_block="TB1:1",
            to_component="PSU1",
            to_terminal="AC-L",
            awg=16,
            circuit_max_current_a=2.5,
            fuse_id="F1",
            fuse_rating_a=5.0,
            insulation_color="Black (UL 1015 105 C 600 V)",
            termination="1.5 mm^2 insulated bootlace ferrule",
            routing_note="Keep strictly inside IP54 barriered mains compartment; >= 8 mm creepage from SELV.",
        ),
        _wire(
            wire_id="W-D02-02",
            net_id="NET-D02-PWR",
            from_component="AC_GFCI",
            from_terminal="N",
            via_terminal_block="TB1:2",
            to_component="PSU1",
            to_terminal="AC-N",
            awg=16,
            circuit_max_current_a=2.5,
            fuse_id="F1",
            fuse_rating_a=5.0,
            insulation_color="White (UL 1015 105 C 600 V)",
            termination="1.5 mm^2 insulated bootlace ferrule",
            routing_note="Route paired with W-D02-01 inside strain-relieved mains gland.",
        ),
        _wire(
            wire_id="W-D02-03",
            net_id="NET-D02-PWR",
            from_component="PSU1",
            from_terminal="+24V",
            via_terminal_block="TB2:1",
            to_component="KEST1",
            to_terminal="13",
            awg=14,
            circuit_max_current_a=12.0,
            fuse_id="F2",
            fuse_rating_a=15.0,
            insulation_color="Brown/Red (SELV +24V)",
            termination="2.5 mm^2 insulated bootlace ferrule + DIN bridge bar",
            routing_note="Main SELV feeder into KEST1, which carries every actuator. Sized >= 1.25x the 12 A PSU rating and >= the 15 A F2 fuse. KEST1:13/14 needs two series contacts rated >= 15 A at 24 V DC.",
        ),
        _wire(
            wire_id="W-D02-04",
            net_id="NET-D02-PWR",
            from_component="TB4",
            from_terminal="0V_COMB_BAR",
            via_terminal_block="TB2:2",
            to_component="PSU1",
            to_terminal="0V",
            awg=14,
            circuit_max_current_a=12.0,
            fuse_id="F2",
            fuse_rating_a=15.0,
            insulation_color="Blue (SELV 0V Star Trunk)",
            termination="2.5 mm^2 insulated bootlace ferrule + DIN bridge bar",
            routing_note="Dedicated 14 AWG 12 A star-point 0 V trunk linking bridged TB4:2/4/7 actuator returns back to PSU1:0V.",
        ),
        _wire(
            wire_id="W-D02-05",
            net_id="NET-D02-PWR",
            from_component="PSU1",
            from_terminal="+24V_BUS",
            via_terminal_block="TB2:5",
            to_component="KSAFE1",
            to_terminal="A1",
            awg=20,
            circuit_max_current_a=0.2,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/Orange (KSAFE1 Coil +24V)",
            termination="0.5 mm^2 insulated ferrule",
            routing_note="Dedicated 1 A F5-fused supply feeding force-guided safety relay coil A1 (independent of MCU1).",
        ),
        _wire(
            wire_id="W-D02-06",
            net_id="NET-D02-PWR",
            from_component="KSAFE1",
            from_terminal="A2",
            via_terminal_block="TB2:6",
            to_component="PSU1",
            to_terminal="0V_BUS",
            awg=20,
            circuit_max_current_a=0.2,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Blue/Red (KSAFE1 Coil 0V)",
            termination="0.5 mm^2 insulated ferrule",
            routing_note="Dedicated KSAFE1 coil A2 return to TB2 0 V star bus (separated from 12 A actuator return trunk).",
        ),
        _wire(
            wire_id="W-D02-07",
            net_id="NET-D02-FAN",
            from_component="PSU1",
            from_terminal="+24V_BUS",
            via_terminal_block="TB2:3",
            to_component="FAN1",
            to_terminal="+24V",
            awg=18,
            circuit_max_current_a=1.2,
            fuse_id="F3",
            fuse_rating_a=3.0,
            insulation_color="Orange (Continuous Odor)",
            termination="1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2",
            routing_note="Unswitched continuous 28 W odor rail; remains active when KSAFE1 opens on occupancy.",
        ),
        _wire(
            wire_id="W-D02-08",
            net_id="NET-D02-FAN",
            from_component="FAN1",
            from_terminal="0V",
            via_terminal_block="TB2:4",
            to_component="PSU1",
            to_terminal="0V_BUS",
            awg=18,
            circuit_max_current_a=1.2,
            fuse_id="F3",
            fuse_rating_a=3.0,
            insulation_color="Blue/White",
            termination="1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2",
            routing_note="Route along rear dry cable duct clear of washdown spray zone.",
        ),
        _wire(
            wire_id="W-D02-09",
            net_id="NET-D02-OCC",
            from_component="KSAFE1",
            from_terminal="S11",
            via_terminal_block="TB3:1",
            to_component="OCC1",
            to_terminal="CH1_NC_IN",
            awg=20,
            circuit_max_current_a=0.1,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/Yellow (STO Ch1 Pulse)",
            termination="0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12",
            routing_note="KSAFE1 Ch1 test-pulse output feeding safety channel 1 of the OCC1 deck switches.",
        ),
        _wire(
            wire_id="W-D02-10",
            net_id="NET-D02-OCC",
            from_component="OCC1",
            from_terminal="CH1_NC_OUT",
            via_terminal_block="TB3:2",
            to_component="KEST1",
            to_terminal="23",
            awg=20,
            circuit_max_current_a=0.1,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/Yellow (STO Ch1 Series)",
            termination="0.5 mm^2 insulated ferrule",
            routing_note="Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open.",
        ),
        _wire(
            wire_id="W-D02-11",
            net_id="NET-D02-WKEY1",
            from_component="WKEY1",
            from_terminal="CH1_NC_OUT",
            via_terminal_block="TB3:3",
            to_component="KSAFE1",
            to_terminal="S12",
            awg=20,
            circuit_max_current_a=0.1,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/Black (STO Ch1 Return)",
            termination="0.5 mm^2 insulated ferrule",
            routing_note="Ch1 return to KSAFE1:S12 through a WKEY1 NC contact, which opens while the walk key is in.",
        ),
        _wire(
            wire_id="W-D02-12",
            net_id="NET-D02-OCC",
            from_component="KSAFE1",
            from_terminal="S21",
            via_terminal_block="TB3:4",
            to_component="OCC1",
            to_terminal="CH2_NC_IN",
            awg=20,
            circuit_max_current_a=0.1,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/Violet (STO Ch2 Pulse)",
            termination="0.5 mm^2 insulated ferrule + splash-sealed 4-pin M12",
            routing_note="Cross-fault monitored Ch2 test-pulse output routed in separate sleeve from Ch1.",
        ),
        _wire(
            wire_id="W-D02-13",
            net_id="NET-D02-OCC",
            from_component="OCC1",
            from_terminal="CH2_NC_OUT",
            via_terminal_block="TB3:5",
            to_component="KEST1",
            to_terminal="33",
            awg=20,
            circuit_max_current_a=0.1,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/Violet (STO Ch2 Series)",
            termination="0.5 mm^2 insulated ferrule",
            routing_note="Series Ch2 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open.",
        ),
        _wire(
            wire_id="W-D02-14",
            net_id="NET-D02-WKEY1",
            from_component="WKEY1",
            from_terminal="CH2_NC_OUT",
            via_terminal_block="TB3:6",
            to_component="KSAFE1",
            to_terminal="S22",
            awg=20,
            circuit_max_current_a=0.1,
            fuse_id="F5",
            fuse_rating_a=1.0,
            insulation_color="Red/White (STO Ch2 Return)",
            termination="0.5 mm^2 insulated ferrule",
            routing_note="Ch2 return to KSAFE1:S22 through a WKEY1 NC contact, which opens while the walk key is in.",
        ),
        _wire(
            wire_id="W-D02-15",
            net_id="NET-D02-ACT1",
            from_component="KSAFE1",
            from_terminal="14",
            via_terminal_block="TB4:1",
            to_component="BELT_M",
            to_terminal="+24V",
            awg=16,
            circuit_max_current_a=6.0,
            fuse_id="F6",
            fuse_rating_a=10.0,
            insulation_color="Sky Blue (Switched Belt)",
            termination="1.5 mm^2 insulated ferrule + IP67 XT60/Deutsch",
            routing_note="STO-gated belt motor supply; dead when KSAFE1 drops. SPR_BRK has its own feed at TB4:8, because charge in the motor can keep this one up.",
        ),
        _wire(
            wire_id="W-D02-16",
            net_id="NET-D02-ACT1",
            from_component="BELT_M",
            from_terminal="0V",
            via_terminal_block="TB4:2",
            to_component="TB4",
            to_terminal="0V_COMB_BAR",
            awg=16,
            circuit_max_current_a=7.25,
            fuse_id="F6",
            fuse_rating_a=10.0,
            insulation_color="Dark Blue (Actuator 0V)",
            termination="1.5 mm^2 insulated ferrule",
            routing_note="Twisted with W-D02-15 to minimize brushless EMI; bridged to TB2:2 via W-D02-04. Also carries the 1.25 A that BELT_M:BRK_OUT returns from SPR_BRK.",
        ),
        _wire(
            wire_id="W-D02-17",
            net_id="NET-D02-ACT2",
            from_component="KSAFE1",
            from_terminal="24",
            via_terminal_block="TB4:3",
            to_component="SCRP_M",
            to_terminal="+24V",
            awg=18,
            circuit_max_current_a=2.5,
            fuse_id="F7",
            fuse_rating_a=5.0,
            insulation_color="Cyan (Switched Scraper)",
            termination="1.0 mm^2 insulated ferrule + IP67 2-pin",
            routing_note="STO-gated under-deck solid-waste scraper supply; 0 V whenever deck occupied.",
        ),
        _wire(
            wire_id="W-D02-18",
            net_id="NET-D02-ACT2",
            from_component="SCRP_M",
            from_terminal="0V",
            via_terminal_block="TB4:4",
            to_component="TB4",
            to_terminal="0V_COMB_BAR",
            awg=18,
            circuit_max_current_a=2.5,
            fuse_id="F7",
            fuse_rating_a=5.0,
            insulation_color="Dark Blue (Actuator 0V)",
            termination="1.0 mm^2 insulated ferrule",
            routing_note="Drip-loop before entering dry side wiring channel; bridged to TB2:2 via W-D02-04.",
        ),
        _wire(
            wire_id="W-D02-19",
            net_id="NET-D02-THERM",
            from_component="KSAFE1",
            from_terminal="34",
            via_terminal_block="TB4:5",
            to_component="TFUSE1",
            to_terminal="IN",
            awg=16,
            circuit_max_current_a=6.5,
            fuse_id="F8",
            fuse_rating_a=10.0,
            insulation_color="Crimson (Heater Feed Upstream)",
            termination="1.5 mm^2 high-temp PTFE ferrule + ceramic crimp",
            routing_note="Terminates strictly on TB4:5 (isolated from TB4:6) feeding series 40 C bimetallic cutoff TFUSE1:IN.",
        ),
        _wire(
            wire_id="W-D02-20",
            net_id="NET-D02-ACT3",
            from_component="TFUSE1",
            from_terminal="OUT",
            via_terminal_block="TB4:6",
            to_component="WASH_V",
            to_terminal="+24V_HEATER_SOL",
            awg=16,
            circuit_max_current_a=6.5,
            fuse_id="F8",
            fuse_rating_a=10.0,
            insulation_color="Crimson/White (Thermal-Gated)",
            termination="1.5 mm^2 high-temp PTFE ferrule + IP67 2-pin",
            routing_note="Dedicated downstream terminal TB4:6 (zero jumper to TB4:5); TFUSE1 open cuts 140 W heater <= 40 C.",
        ),
        _wire(
            wire_id="W-D02-21",
            net_id="NET-D02-ACT3",
            from_component="WASH_V",
            from_terminal="0V",
            via_terminal_block="TB4:7",
            to_component="TB4",
            to_terminal="0V_COMB_BAR",
            awg=16,
            circuit_max_current_a=6.5,
            fuse_id="F8",
            fuse_rating_a=10.0,
            insulation_color="Dark Blue (Actuator 0V)",
            termination="1.5 mm^2 high-temp PTFE ferrule",
            routing_note="Route inside silicone sleeve above sloped sump pan rim; bridged to TB2:2 via W-D02-04.",
        ),
        _wire(
            wire_id="W-D02-22",
            net_id="NET-D02-CMD",
            from_component="PSU1",
            from_terminal="+24V_LPS",
            via_terminal_block="TB2:7",
            to_component="MCU1",
            to_terminal="5V_BUCK_IN",
            awg=22,
            circuit_max_current_a=0.25,
            fuse_id="F4",
            fuse_rating_a=0.5,
            insulation_color="Violet (LPS Logic Feed)",
            termination="0.34 mm^2 insulated ferrule",
            routing_note="Feeds isolated 24 V -> 5 V UL Class 2 / LPS buck module powering non-safety MCU1 only.",
        ),
        _wire(
            wire_id="W-D02-23",
            net_id="NET-D02-CMD",
            from_component="MCU1",
            from_terminal="5V_BUCK_0V",
            via_terminal_block="TB2:8",
            to_component="PSU1",
            to_terminal="0V_BUS",
            awg=22,
            circuit_max_current_a=0.25,
            fuse_id="F4",
            fuse_rating_a=0.5,
            insulation_color="Gray/Blue (LPS 0V)",
            termination="0.34 mm^2 insulated ferrule",
            routing_note="Dedicated 0 V return for isolated 5 V LPS buck supply.",
        ),
        _wire(
            wire_id="W-D02-24",
            net_id="NET-D02-CMD",
            from_component="MCU1",
            from_terminal="OPTO_TX_PAIR",
            via_terminal_block="TB2:9",
            to_component="BELT_M",
            to_terminal="EN",
            awg=22,
            circuit_max_current_a=0.05,
            fuse_id="F4",
            fuse_rating_a=0.5,
            insulation_color="Slate Gray (Shielded Twisted Pair)",
            termination="0.34 mm^2 insulated ferrule + JST-XH (sig + opto ref)",
            routing_note="Separate non-safety optocoupled command pair (dedicated TB2:9); zero connection to KSAFE1 or TB3.",
        ),
    ]

    _add_relay_wires(
        "D02", terminal_blocks, wiring_harness, estop_id="PAW1", more_commands=("SCRP_M", "WASH_V"),
        reports=("TEMP1", "FAN1", "DP1", "DIAL1", "LED1"), has_walk_key=True,
    )

    mechanical_linkages = [
        _linkage(
            linkage_id="LK-D02-01",
            net_id="NET-D02-PASS",
            from_component="BELT_M",
            to_component="SPR_BRK",
            mechanism="8.0 N*m electromagnetic spring-applied fail-safe brake keyed onto rear Ø20 mm 304 SS drive shaft",
            preload_or_clearance=f"0.30 mm air gap energized; 8.0 N*m holding torque at 0 V ({pack['drive_and_safety_screening']['sto_stopping_distance_mm']} mm analytical stop from 0.45 m/s)",
            tolerance_ref="TS-D02-02",
            fastener_ref="FJ-D02-01",
            verification_note="Verify shaft locks solid by hand at 0 V and halts <= 50.0 mm on CTP-03 mains plug pull.",
        ),
    ]

    pre_power_safety_gates = [
        {
            "gate_id": "PPG-D02-01",
            "title": "Mains-to-SELV & Chassis Isolation Check (Power OFF)",
            "instrument": "Calibrated multimeter (Ohm / continuity mode, AC cord unplugged)",
            "check_procedure": "Measure resistance between TB1:1/TB1:2 (AC-L/N) and TB2:1/TB2:2 (+24 V / 0 V SELV) and aluminum chassis.",
            "pass_criterion": "Open circuit (> 10 MOhm); zero continuity between mains AC and SELV or chassis.",
        },
        _mcu_gate("PPG-D02-02", wiring_harness),
        {
            "gate_id": "PPG-D02-03",
            "title": "Dual-Channel OCC1 and PAW1 Open-on-Trip Check",
            "instrument": (
                "Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, "
                f"and for PAW1 at {_pair_text(wiring_harness, 'PAW1', 'CH1_NC_IN', 'CH1_NC_OUT')} "
                f"and {_pair_text(wiring_harness, 'PAW1', 'CH2_NC_IN', 'CH2_NC_OUT')}"
            ),
            "check_procedure": _occupancy_check("d02", ", and trigger the apron and the E-stop (PAW1)"),
            "pass_criterion": "Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm).",
        },
        {
            "gate_id": "PPG-D02-04",
            "title": "Series 40 C Mechanical TFUSE1 Continuity & Non-Bypass Audit",
            "instrument": "Multimeter continuity + physical trace of TB4:5 (W-D02-19) vs TB4:6 (W-D02-20)",
            "check_procedure": "Unplug TFUSE1 quick-disconnect and check continuity from TB4:5 (KSAFE1:34) to TB4:6 / WASH_V:+24V_HEATER_SOL.",
            "pass_criterion": "Open circuit (> 1 MOhm) between TB4:5 and TB4:6 when TFUSE1 is lifted; confirms zero bypass of mechanical thermal cutoff.",
        },
        {
            "gate_id": "PPG-D02-05",
            "title": "Fuse Rating & Polarity Pre-Energization Audit",
            "instrument": "Visual inspection + multimeter diode/ohm check across TB2/TB4",
            "check_procedure": "Verify F1=5A, F2=15A, F3=3A, F4=0.5A, F5=1A, F6=10A, F7=5A, F8=10A, F9=1A, F10=2A seated and > 100 Ohm between +24V and 0V rails.",
            "pass_criterion": "All 10 branch fuses match schedule and zero dead-short on +24 V SELV or switched actuator buses.",
        },
        _relay_gate("D02", wiring_harness),
    ]

    assembly_stages = [
        {
            "stage_num": 1,
            "stage_id": "STG-D02-01",
            "title": "Chassis Skirts, Sloped 304 SS Sump Pan & Deck Switches",
            "dxf_plates": ["d02_side_chassis_plate", "d02_sump_drip_pan"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D02-01"), _joint_ref(joints_by_id, "FJ-D02-06")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D02-06")],
            "instructions": [
                "Inspect both 6 mm 6061-T6 side chassis skirts (d02_side_chassis_plate.dxf) for a clean Y=-64 (Z=34..118 mm) drawer cutout and two pairs of Ø5.5 mm holes.",
                "Bolt skirts to the 2 mm 304 SS sloped sump pan (d02_sump_drip_pan.dxf, Z=24..34 mm leaving +2.0 mm below drawer) using FJ-D02-01 M6x20 A4 hardware torqued to 6.5 N*m, and verify overall width <= 720 mm (+9 mm hardware) clears a 760 mm doorway (TS-D02-06).",
                _fit_switches("d02", "FJ-D02-06", (0,), "inside the skirts at those holes"),
            ],
        },
        {
            "stage_num": 2,
            "stage_id": "STG-D02-02",
            "title": "Belt on Its Own Side Plates: 6204-2RS Drum Rollers, Drive, 65 Perforated Slats & Forward Suction Baffle",
            "dxf_plates": ["d02_belt_side_plate", "d02_perforated_slat_profile"],
            "printable_parts": ["d02_underbelt_glide_rail_clip"],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D02-02"), _stack_ref(stacks_by_id, "TS-D02-01")],
            "instructions": [
                "Slip-fit 4x waterproof 6204-2RS bearings into the unilateral H7 Ø47 mm bores of both belt side plates (d02_belt_side_plate.dxf, 1118.0 mm apart; 0.000..+0.036 mm fit, TS-D02-02) and seat external stainless circlips.",
                "Join the two plates with the crossbars (X=-420, +550). Mount the 6x d02_underbelt_glide_rail_clip saddles along twin longitudinal rails (Y=+/-93.35 mm, 186.7 mm clear span), then the 10 mm POM-C side tracks and both roller hoods.",
                "Hang the 4 mm stainless under-deck forward suction baffle from the crossbars (X=-120..+555 mm, Z=222..226 mm) so 55 CFM negative pressure focuses strictly on the 8 rear relief slats.",
                "Fit Ø20 mm 304 SS shafts, 8.0 N*m fail-safe spring brake (LK-D02-01), 24 V belt drive, and 65 POM-C drainage slats, which close the loop with 7.8 mm of slack; verify every inter-slat gap <= 3.0 mm nominal (<= 3.45 mm WC, TS-D02-01).",
                _seat_piece("belt"),
            ],
        },
        {
            "stage_num": 3,
            "stage_id": "STG-D02-03",
            "title": "Under-Deck Scraper Bar, Wash/Air-Knife Manifold & 80 mm Waste Drawer",
            "dxf_plates": ["d02_scraper_blade_bar"],
            "printable_parts": ["d02_wash_nozzle_manifold_block"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D02-04")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D02-03"), _stack_ref(stacks_by_id, "TS-D02-04")],
            "instructions": [
                "Clamp the Shore-60A silicone wiper lip onto d02_scraper_blade_bar.dxf using FJ-D02-04 M5x14 A4 hardware at 3.5 N*m. Hang the scraper and SCRP_M from the belt side plates on its Ø24 mm shaft, never from the chassis, where it would push the belt up. Adjust slotted mounts for 1.20 mm preload against return slats at Z=167 mm (TS-D02-03).",
                "Install 2x d02_wash_nozzle_manifold_block assemblies beneath the belt return path with 40 C mechanical bimetallic TFUSE1 thermally bonded to the heater block.",
                "Seat the 80 mm HDPE dual-compartment waste drawer on stainless slides at Rev C datum Z=36..116 mm inside the Z=34..118 mm bay (2.00 mm top/bottom clearance, TS-D02-04).",
            ],
        },
        {
            "stage_num": 4,
            "stage_id": "STG-D02-04",
            "title": "Rear Carbon Plenum, 55 CFM Radial Impeller & 1.8 kg Carbon Bed",
            "dxf_plates": ["d02_carbon_baffle_plate"],
            "printable_parts": ["d02_radial_impeller_176mm"],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D02-05")],
            "instructions": [
                "Bolt d02_carbon_baffle_plate.dxf (Ø188 mm intake port) to the rear plenum box with closed-cell EPDM perimeter gasket.",
                "Mount the balanced PETG-CF d02_radial_impeller_176mm on the 24 V brushless blower shaft and spin by hand to verify 6.00 mm radial tip clearance (5.10..6.90 mm WC, TS-D02-05).",
                "Load the 1.8 kg pelletized activated-carbon bed (340 x 220 x 48 mm, 0.138 s EBCT) + washable mesh pre-filter cartridge.",
            ],
        },
        {
            "stage_num": 5,
            "stage_id": "STG-D02-05",
            "title": "Perimeter Stanchions, Stepped Splash Guards & Rear Anti-Tip Anchors",
            "dxf_plates": ["d02_splash_guard_panel"],
            "printable_parts": ["d02_load_cell_isolation_mount"],
            "fastener_joints": [
                _joint_ref(joints_by_id, "FJ-D02-02"),
                _joint_ref(joints_by_id, "FJ-D02-03"),
                _joint_ref(joints_by_id, "FJ-D02-05"),
            ],
            "tolerance_checks": [],
            "instructions": [
                "Install the 4x d02_load_cell_isolation_mount corner feet. Their recesses stay empty, because the deck switches sit under the belt.",
                "Torque perimeter 28 mm stanchions & upper guard rails to side skirts using FJ-D02-02 M6x20 A4 hardware at 6.0 N*m.",
                "Fasten both stepped 6 mm polycarbonate splash guards (d02_splash_guard_panel.dxf) with EPDM bonded washers using FJ-D02-03 at 2.8 N*m (avoid over-torquing polycarbonate).",
                "Anchor ASTM-F2057 rear wall anti-tip brackets using FJ-D02-05 M8x60 A4 structural anchors at 12.0 N*m prior to any static proof loading.",
            ],
        },
        {
            "stage_num": 6,
            "stage_id": "STG-D02-06",
            "title": "DIN Rail Enclosure, TB1-TB4 Terminal Strips, IEC Class II PSU & Relays",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Mount IP54 rear electrical enclosure completely outside and above the washdown splash plane with downward cable-gland drip loops.",
                "Snap TB1 (barriered AC mains), TB2 (24 V SELV main), TB3 (red STO safety), TB4 (sky-blue switched actuators), IEC Class II 24 V 12 A SELV PSU, the force-guided KEST1, KSAFE1 and KWALK1 relays, and KCMD1 and KCMD2 onto 35 mm DIN rail.",
                "Install clear polycarbonate touch-safe barrier over TB1 mains terminals and affix qualified-review AC shock warning label.",
                "Mount RST1 where the whole deck is in view and WKEY1 on the front rail. Tie the walk key to a cord that clips to the dog's harness.",
                "Mount DIAL1 and LED1 beside WKEY1. Solder a 1.2 kOhm resistor in series at each end of the dial's track.",
            ],
        },
        {
            "stage_num": 7,
            "stage_id": "STG-D02-07",
            "title": f"Point-to-Point Harness Termination (W-D02-01..{wiring_harness[-1]['wire_id']}) & Ferrule Tug Test",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                f"Crimp color-coded UL 1015/2464 wires W-D02-01 through {wiring_harness[-1]['wire_id']} with properly sized bootlace ferrules (high-temp PTFE ferrules on W-D02-19..21) and perform a firm 20 N tug check on every terminal.",
                f"Wire the dual-channel loops of KSAFE1 (OCC1->KEST1->WKEY1 NC), KEST1 (PAW1) and KWALK1 (WKEY1 NO) through TB3:1..24, separated from 120 V AC mains (TB1) and 5 V LPS logic (TB2:{_mcu_terminals(wiring_harness)}).",
                "Wire the four deck switches in series: one contact of each between TB3:1 and TB3:2, the other between TB3:4 and TB3:5. Leave a loose loop in every cable to BELT_M, SPR_BRK and SCRP_M, so that none of them holds the belt up.",
                _set_switches("d02"),
                f"Wire SPR_BRK from its own KSAFE1 and KWALK1 contacts at TB4:8 ({next(w['wire_id'] for w in wiring_harness if w['from_component'] == 'KSAFE1' and w['to_component'] == 'SPR_BRK')} and {next(w['wire_id'] for w in wiring_harness if w['from_component'] == 'KWALK1' and w['to_component'] == 'SPR_BRK')}), back through BELT_M:BRK_OUT at TB4:9 ({next(w['wire_id'] for w in wiring_harness if w['from_component'] == 'SPR_BRK' and w['to_component'] == 'BELT_M')}). Fit the varistor across its coil, never a plain diode.",
                f"Verify TB4:5 (W-D02-19 -> TFUSE1:IN) and TB4:6 (TFUSE1:OUT -> W-D02-20 -> WASH_V) have ZERO bridge jumper, and confirm MCU1 connects exclusively via TB2:{_mcu_terminals(wiring_harness)}. It has no wire to TB3, and only the Y32, complementary NC aux, and KCMD1/KCMD2 NO EDM status outputs reach it from the relays.",
            ],
        },
        {
            "stage_num": 8,
            "stage_id": "STG-D02-08",
            "title": "Pre-Power Multimeter Gates (PPG-D02-01..06) & Unmanned CTP-01..CTP-06 Qualification",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "With AC cord unplugged, pass all 6 Pre-Power Multimeter Safety Gates (PPG-D02-01 through PPG-D02-06) and record readings.",
                "Energize via residential GFCI outlet only after qualified owner inspection; verify 24.0 V DC on TB2:1 and 0.0 V on TB4 until RST1 is pressed and let go, then 0.0 V on TB4 while 5.0 kg dummy ballast rests on deck with the walk key out.",
                PRESS_CORNERS,
                "Execute unmanned CTP-01 through CTP-06 using docs/D02_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).",
            ],
        },
    ]

    return {
        "schema": BUILD_MANUAL_SCHEMA,
        "schema_version": 1,
        "machine_id": "d02",
        "code": "D02",
        "display_name": pack["display_name"],
        "cad_revision": pack["cad_revision"],
        "power_architecture": "120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 12 A (288 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel Hardware STO (KSAFE1) + Walk-Mode Belt Relay (KWALK1 + WKEY1) + 40 C Mechanical TFUSE1",
        "mains_safety_warning": "QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All deck/sump circuits operate strictly at <= 24 V DC SELV.",
        "diagram_svg_path": "docs/manuals/d02_harness_diagram.svg",
        "manual_md_path": "docs/D02_BUILD_AND_WIRING_MANUAL.md",
        "shop_checklist_md_path": "docs/D02_SHOP_CHECKLIST.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "source_artifacts": {
            "sub_bom": "machines/d02/sub-bom.json",
            "safety_wiring": "machines/d02/safety-wiring.json",
            "dxf_pack": "machines/d02/dxf-pack.json",
            "bench_pack": "machines/d02/bench-prototype-pack.json",
            "printable_stl_pack": "machines/printable-stl-pack.json",
            "ctp_template": "bench_logs/d02_ctp_template.json",
            "dxf_plate_ids": [p["plate_id"] for p in dxf["plates"]],
            "printable_part_names": printables,
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "safety_net_count": len(safety["nets"]),
        },
        "electrical_wire_count": len(wiring_harness),
        "terminal_blocks": terminal_blocks,
        "wiring_harness": wiring_harness,
        "mechanical_linkages": mechanical_linkages,
        "pre_power_safety_gates": pre_power_safety_gates,
        "assembly_stages": assembly_stages,
        "shop_checklist": _build_shop_checklist_data("d02", intake),
    }


def _build_d03_manual(ctx: dict[str, Any]) -> dict[str, Any]:
    pack = ctx["packs_all"]["d03"]
    safety = ctx["safety_all"]["d03"]
    dxf = ctx["dxf_all"]["d03"]
    sub_bom = ctx["sub_boms"]["d03"]
    printables = [p["part_name"] for p in ctx["printables"]["parts"] if p["machine_id"] == "d03"]
    intake = ctx["intake_templates"]["d03"]

    joints_by_id = {j["joint_id"]: j for j in pack["fastener_joints"]}
    stacks_by_id = {s["stack_id"]: s for s in pack["tolerance_stackups"]}

    terminal_blocks = [
        {
            "block_id": "TB1",
            "title": "Isolated Mains AC Input Strip (Upper Cabinet IP54 Barriered, Qualified Review Required)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "120 V AC GFCI-protected upstream only -> F1 5 A DIN fuse holder -> IEC Class II 192 W PSU",
            "color_code": "Gray / Barriered AC Cover",
            "terminals": [
                {"terminal": "TB1:1", "signal": "AC-L (via F1 5 A DIN fuse holder)", "connected_wires": ["W-D03-01"]},
                {"terminal": "TB1:2", "signal": "AC-N (return to GFCI cord)", "connected_wires": ["W-D03-02"]},
            ],
        },
        {
            "block_id": "TB2",
            "title": "24 V DC SELV Bus, 40 CFM Blower, Relay Supplies & Isolated 5 V LPS Logic (TB2:14 is live only while KEST1 is closed)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "24 V DC SELV (UL 62368-1 ES1, 8 A / 192 W max) + isolated < 100 VA UL Class 2 / LPS 5 V buck",
            "color_code": "Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS)",
            "terminals": [
                {"terminal": "TB2:1", "signal": "+24 V Main Power Bus (via F2 10 A DIN fuse)", "connected_wires": ["W-D03-03"]},
                {"terminal": "TB2:2", "signal": "0 V SELV Star-Point Bus (16 AWG trunk from TB4:0V bar)", "connected_wires": ["W-D03-04"]},
                {"terminal": "TB2:3", "signal": "+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)", "connected_wires": ["W-D03-05"]},
                {"terminal": "TB2:4", "signal": "0 V KSAFE1 Relay Coil Return A2", "connected_wires": ["W-D03-06"]},
                {"terminal": "TB2:5", "signal": "+24 V Continuous 40 CFM Carbon Tower Blower (via F3 3 A DIN fuse)", "connected_wires": ["W-D03-07"]},
                {"terminal": "TB2:6", "signal": "0 V Continuous Blower Return", "connected_wires": ["W-D03-08"]},
                {"terminal": "TB2:7", "signal": "+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)", "connected_wires": ["W-D03-20"]},
                {"terminal": "TB2:8", "signal": "0 V Isolated 5 V LPS Buck Return", "connected_wires": ["W-D03-21"]},
                {"terminal": "TB2:9", "signal": "Isolated Optocoupled MCU1 -> GATE_M EN Signal Pair (non-safety)", "connected_wires": ["W-D03-22"]},
            ],
        },
        {
            "block_id": "TB3",
            "title": "Safety Loop Strip (KSAFE1: OCC1 + KEST1 + STOW1 | KEST1: PAW1 + RST1)",
            "domain_id": "DOM-STO",
            "voltage_rating": "24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1)",
            "color_code": "Crimson / Safety Red",
            "terminals": [
                {"terminal": "TB3:1", "signal": "STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)", "connected_wires": ["W-D03-09"]},
                {"terminal": "TB3:2", "signal": "STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)", "connected_wires": ["W-D03-10"]},
                {"terminal": "TB3:3", "signal": "STO Ch1 Monitor Return (STOW1:CH1_NC_OUT -> KSAFE1:S12)", "connected_wires": ["W-D03-11"]},
                {"terminal": "TB3:4", "signal": "STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)", "connected_wires": ["W-D03-12"]},
                {"terminal": "TB3:5", "signal": "STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)", "connected_wires": ["W-D03-13"]},
                {"terminal": "TB3:6", "signal": "STO Ch2 Monitor Return (STOW1:CH2_NC_OUT -> KSAFE1:S22)", "connected_wires": ["W-D03-14"]},
            ],
        },
        {
            "block_id": "TB4",
            "title": "KSAFE1-Switched Rotary Gate & Isolated TFUSE1 Mist-Rinse Bus (DOM-ACT)",
            "domain_id": "DOM-ACT",
            "voltage_rating": "24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1, PAW1 or STOW1 opens)",
            "color_code": "Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged)",
            "terminals": [
                {"terminal": "TB4:1", "signal": "Switched Rotary Gate +24 V (via F6 5 A DIN fuse)", "connected_wires": ["W-D03-15"]},
                {"terminal": "TB4:2", "signal": "Rotary Gate 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D03-16"]},
                {"terminal": "TB4:3", "signal": "Switched Mist-Rinse Feed Upstream of TFUSE1 ONLY (via F7 8 A DIN fuse)", "connected_wires": ["W-D03-17"]},
                {"terminal": "TB4:4", "signal": "Thermal-Gated Mist-Rinse Supply Strictly Downstream of TFUSE1:OUT", "connected_wires": ["W-D03-18"]},
                {"terminal": "TB4:5", "signal": "Mist-Rinse Heater/Valve 0 V Return (bridged to TB4 0 V comb bar)", "connected_wires": ["W-D03-19"]},
            ],
        },
    ]

    wiring_harness = [
        _wire(wire_id="W-D03-01", net_id="NET-D03-PWR", from_component="AC_GFCI", from_terminal="L", via_terminal_block="TB1:1", to_component="PSU1", to_terminal="AC_L", awg=16, circuit_max_current_a=1.80, fuse_id="F1", fuse_rating_a=5.0, insulation_color="Black (AC Hot)", termination="Insulated bootlace ferrule", routing_note="Barriered AC channel in upper wall cabinet; qualified review required"),
        _wire(wire_id="W-D03-02", net_id="NET-D03-PWR", from_component="PSU1", from_terminal="AC_N", via_terminal_block="TB1:2", to_component="AC_GFCI", to_terminal="N", awg=16, circuit_max_current_a=1.80, fuse_id="F1", fuse_rating_a=5.0, insulation_color="White (AC Neutral)", termination="Insulated bootlace ferrule", routing_note="Paired in strain-relieved upper cabinet grommet"),
        _wire(wire_id="W-D03-03", net_id="NET-D03-PWR", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:1", to_component="KEST1", to_terminal="13", awg=16, circuit_max_current_a=8.00, fuse_id="F2", fuse_rating_a=10.0, insulation_color="Amber (+24 V SELV)", termination="Bootlace ferrule", routing_note="192 W SELV main feed via F2 10 A DIN fuse into KEST1, which carries every actuator. KEST1:13/14 needs two series contacts rated >= 10 A at 24 V DC"),
        _wire(wire_id="W-D03-04", net_id="NET-D03-PWR", from_component="TB4", from_terminal="0V_BAR", via_terminal_block="TB2:2", to_component="PSU1", to_terminal="0V", awg=16, circuit_max_current_a=8.00, fuse_id="F2", fuse_rating_a=10.0, insulation_color="Dark Blue (0 V SELV)", termination="Bootlace ferrule", routing_note="Star-point 0 V trunk from TB4 bridged comb bar back to PSU1 0 V"),
        _wire(wire_id="W-D03-05", net_id="NET-D03-PWR", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:3", to_component="KSAFE1", to_terminal="A1", awg=20, circuit_max_current_a=0.30, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Amber/White (+24 V Coil)", termination="Bootlace ferrule", routing_note="Dedicated KSAFE1 A1 relay coil power via F5 1 A DIN fuse (separate from S11/S21)"),
        _wire(wire_id="W-D03-06", net_id="NET-D03-PWR", from_component="KSAFE1", from_terminal="A2", via_terminal_block="TB2:4", to_component="PSU1", to_terminal="0V", awg=20, circuit_max_current_a=0.30, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Blue/White (0 V Coil)", termination="Bootlace ferrule", routing_note="Dedicated KSAFE1 A2 relay coil return"),
        _wire(wire_id="W-D03-07", net_id="NET-D03-FAN", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:5", to_component="FAN1", to_terminal="+24V", awg=18, circuit_max_current_a=0.90, fuse_id="F3", fuse_rating_a=3.0, insulation_color="Green (+24 V Odor Rail)", termination="Bootlace ferrule + IP65 plug", routing_note="Unswitched continuous 40 CFM vertical carbon tower blower feed (19 W)"),
        _wire(wire_id="W-D03-08", net_id="NET-D03-FAN", from_component="FAN1", from_terminal="0V", via_terminal_block="TB2:6", to_component="PSU1", to_terminal="0V", awg=18, circuit_max_current_a=0.90, fuse_id="F3", fuse_rating_a=3.0, insulation_color="Green/Black (0 V Odor)", termination="Bootlace ferrule + IP65 plug", routing_note="Continuous 40 CFM blower return"),
        _wire(wire_id="W-D03-09", net_id="NET-D03-OCC", from_component="KSAFE1", from_terminal="S11", via_terminal_block="TB3:1", to_component="OCC1", to_terminal="CH1_NC_IN", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red (STO Ch1)", termination="Bootlace ferrule + IP67 M8", routing_note="Dual-channel STO Ch1 pulse out to OCC1 deck occupancy NC switch"),
        _wire(wire_id="W-D03-10", net_id="NET-D03-OCC", from_component="OCC1", from_terminal="CH1_NC_OUT", via_terminal_block="TB3:2", to_component="KEST1", to_terminal="23", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Orange (STO Ch1 Mid)", termination="Bootlace ferrule", routing_note="Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open"),
        _wire(wire_id="W-D03-11", net_id="NET-D03-FOLD", from_component="STOW1", from_terminal="CH1_NC_OUT", via_terminal_block="TB3:3", to_component="KSAFE1", to_terminal="S12", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/White (STO Ch1 Ret)", termination="Bootlace ferrule + hinge flex loop", routing_note="STO Ch1 monitor return from the fold switch strictly to KSAFE1:S12 (zero MCU1 tap)"),
        _wire(wire_id="W-D03-12", net_id="NET-D03-OCC", from_component="KSAFE1", from_terminal="S21", via_terminal_block="TB3:4", to_component="OCC1", to_terminal="CH2_NC_IN", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Black (STO Ch2)", termination="Bootlace ferrule + IP67 M8", routing_note="Independent STO Ch2 pulse out to redundant OCC1 Ch2 NC switch"),
        _wire(wire_id="W-D03-13", net_id="NET-D03-OCC", from_component="OCC1", from_terminal="CH2_NC_OUT", via_terminal_block="TB3:5", to_component="KEST1", to_terminal="33", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Yellow (STO Ch2 Mid)", termination="Bootlace ferrule", routing_note="Series Ch2 link from OCC1 Ch2 into a second KEST1 NO contact"),
        _wire(wire_id="W-D03-14", net_id="NET-D03-FOLD", from_component="STOW1", from_terminal="CH2_NC_OUT", via_terminal_block="TB3:6", to_component="KSAFE1", to_terminal="S22", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Blue (STO Ch2 Ret)", termination="Bootlace ferrule + hinge flex loop", routing_note="STO Ch2 cross-fault monitored return from the fold switch to KSAFE1:S22"),
        _wire(wire_id="W-D03-15", net_id="NET-D03-ACT1", from_component="KSAFE1", from_terminal="14", via_terminal_block="TB4:1", to_component="GATE_M", to_terminal="+24V", awg=18, circuit_max_current_a=1.50, fuse_id="F6", fuse_rating_a=5.0, insulation_color="Sky Blue (Switched Gate)", termination="Bootlace ferrule + IP65 plug", routing_note="STO-gated 24 V rotary odor-drum gearmotor supply (32 W peak)"),
        _wire(wire_id="W-D03-16", net_id="NET-D03-ACT1", from_component="GATE_M", from_terminal="0V", via_terminal_block="TB4:2", to_component="TB4", to_terminal="0V_BAR", awg=18, circuit_max_current_a=1.50, fuse_id="F6", fuse_rating_a=5.0, insulation_color="Dark Blue (0 V Gate)", termination="Bootlace ferrule", routing_note="Rotary drum gearmotor 0 V return to TB4 bridged 0 V comb bar"),
        _wire(wire_id="W-D03-17", net_id="NET-D03-THERM", from_component="KSAFE1", from_terminal="24", via_terminal_block="TB4:3", to_component="TFUSE1", to_terminal="IN", awg=16, circuit_max_current_a=5.00, fuse_id="F7", fuse_rating_a=8.0, insulation_color="Red/Sky (Switched Mist Pre-TFUSE)", termination="High-temp PTFE crimp ferrule", routing_note="Upstream of 40 C mechanical bimetallic TFUSE1 ONLY (disjoint from TB4:4)"),
        _wire(wire_id="W-D03-18", net_id="NET-D03-ACT2", from_component="TFUSE1", from_terminal="OUT", via_terminal_block="TB4:4", to_component="MIST_V", to_terminal="+24V", awg=16, circuit_max_current_a=5.00, fuse_id="F7", fuse_rating_a=8.0, insulation_color="Orange (Thermal-Protected Mist)", termination="High-temp PTFE crimp + IP67 plug", routing_note="Strictly downstream of TFUSE1:OUT on isolated TB4:4 feeding 115 W mist heater/valve"),
        _wire(wire_id="W-D03-19", net_id="NET-D03-ACT2", from_component="MIST_V", from_terminal="0V", via_terminal_block="TB4:5", to_component="TB4", to_terminal="0V_BAR", awg=16, circuit_max_current_a=5.00, fuse_id="F7", fuse_rating_a=8.0, insulation_color="Dark Blue (0 V Mist)", termination="High-temp PTFE crimp ferrule", routing_note="Mist-rinse 0 V return to TB4 bridged 0 V comb bar"),
        _wire(wire_id="W-D03-20", net_id="NET-D03-CMD", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:7", to_component="MCU1", to_terminal="5V_BUCK_IN", awg=22, circuit_max_current_a=0.25, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Gray (+24V->5V LPS Buck)", termination="Bootlace ferrule", routing_note="Isolated < 100 VA UL Class 2 / LPS buck feed powering non-safety MCU1"),
        _wire(wire_id="W-D03-21", net_id="NET-D03-CMD", from_component="MCU1", from_terminal="5V_BUCK_0V", via_terminal_block="TB2:8", to_component="PSU1", to_terminal="0V", awg=22, circuit_max_current_a=0.25, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Gray/Black (0 V LPS Buck)", termination="Bootlace ferrule", routing_note="Isolated 5 V LPS buck return"),
        _wire(wire_id="W-D03-22", net_id="NET-D03-CMD", from_component="MCU1", from_terminal="OPTO_TX", via_terminal_block="TB2:9", to_component="GATE_M", to_terminal="EN", awg=22, circuit_max_current_a=0.05, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Violet/White (Opto Non-Safety)", termination="Shielded twisted pair + ferrule", routing_note="Optocoupled non-safety phase enable to GATE_M; zero KSAFE1/TB3 access"),
    ]

    _add_relay_wires(
        "D03", terminal_blocks, wiring_harness, estop_id="PAW1", more_commands=("MIST_V",),
        reports=("TEMP1", "LED1"), has_fold_switch=True,
    )

    mechanical_linkages = [
        _linkage(
            linkage_id="LK-D03-01",
            net_id="NET-D03-PASS",
            from_component="STOW1",
            to_component="STRUT1",
            mechanism=(
                "Twin 300 N pull-type gas springs above the deck, on outboard M8 ball studs (Y=+/-320 mm, clear of splash wings; "
                f"cabinet stud at X={fold_deck.CABINET_PIN_MM[0]:.0f}, Z={fold_deck.CABINET_PIN_MM[1]:.0f} mm and "
                f"deck stud at X={fold_deck.DECK_PIN_MM[0]:.0f}, Z={fold_deck.DECK_PIN_MM[1]:.0f} mm). They turn the deck about "
                "its Ø12 mm hardened shaft at X=-58, Z=152 mm (28 mm from rail rear edge matching DXF)"
            ),
            preload_or_clearance=(
                "0.015..0.065 mm bronze bushing running fit; 2 mm between the deck rails' R36 ends and the fixed rails. "
                f"The springs lift with {fold_deck.springs_nm(0.0):.1f} N*m against the deck's {fold_deck.weight_nm(0.0):.1f} N*m, "
                f"at <= 45 deg/s ({fold_deck.free_fold()[1]:.1f} deg/s simulated peak)"
            ),
            tolerance_ref="TS-D03-02",
            fastener_ref="FJ-D03-03",
            verification_note=(
                "Swing both splash wings in, unlatch the deck, stand clear and let it fold itself through 88 deg: <= 45 deg/s. It is "
                "fastest as it lands on the two rubber buffers, which should give about "
                f"{fold_deck.landing()[0]:.1f} mm. Then push it down at the front edge, which should take about "
                f"{fold_deck.push_down_n():.0f} N at most."
            ),
        ),
        _linkage(
            linkage_id="LK-D03-02",
            net_id="NET-D03-PASS",
            from_component="STOW1",
            to_component="STRUT1",
            mechanism="PETG-CF positive-opening hinge cam bracket (d03_stow_interlock_cam_bracket) actuating dual-channel STOW1 NC switch at hinge line",
            preload_or_clearance="2.80 mm nominal plunger overtravel (1.90..3.70 mm WC); breaks both NC contacts within <= 5 deg deck lift",
            tolerance_ref="TS-D03-03",
            fastener_ref="FJ-D03-02",
            verification_note=(
                "Lift deck front edge 10 mm off floor latch; multimeter confirms open circuit on both "
                f"{_pair_text(wiring_harness, 'STOW1', 'CH1_NC_IN', 'CH1_NC_OUT')} and "
                f"{_pair_text(wiring_harness, 'STOW1', 'CH2_NC_IN', 'CH2_NC_OUT')}."
            ),
        ),
        _linkage(
            linkage_id="LK-D03-03",
            net_id="NET-D03-PASS",
            from_component="STRUT1",
            to_component="STRUT1",
            mechanism="Twin positive mechanical floor-latch detent guides (d03_fold_latch_detent_housing) locking deck level during walk and upright when folded",
            preload_or_clearance=f"Folded, the deck's feet reach {fold_deck.folded_depth_mm():.0f} mm from the wall. The cabinet alone is 280 mm deep",
            tolerance_ref="TS-D03-03",
            fastener_ref="FJ-D03-02",
            verification_note="Confirm positive audible latch click in both deployed (0 deg) and stowed (+88 deg) postures.",
        ),
        _linkage(
            linkage_id="LK-D03-04",
            net_id="NET-D03-PASS",
            from_component="STRUT1",
            to_component="STRUT1",
            mechanism="Twin 6 mm 6061-T6 interlocking French-cleat wall bars (d03_french_cleat_wall_bar) bolted into two 16 in (406.4 mm) structural wood studs",
            preload_or_clearance=(
                "24x9 mm horizontal M8 slots absorb +/-3.5 mm framing wander (3.5..11.5 mm WC); 8x M8x75 lag bolts "
                f"({pack['drive_and_safety_screening']['wall_stud_pullout_sf']}x pullout SF)"
            ),
            tolerance_ref="TS-D03-04",
            fastener_ref="FJ-D03-01",
            verification_note="Verify solid wood-stud embedment (never drywall toggles) and torque FJ-D03-01 to 14.0 N*m before hanging cabinet.",
        ),
        _linkage(
            linkage_id="LK-D03-05",
            net_id="NET-D03-PASS",
            from_component="STRUT1",
            to_component="STRUT1",
            mechanism=(
                "Two splash wings on 450 mm stainless piano hinges (pins at X=-135, Y=+/-279.5 mm). Each swings in behind the deck. "
                f"Out, its front edge rests at two heights against a stop on the deck rail, held by a {splash_wing.MAGNET_N:.0f} N magnet"
            ),
            preload_or_clearance=(
                f"A {splash_wing.LEAN_N:.0f} N lean bends a wing {splash_wing.lean()[0]:.1f} mm at most and pulls {splash_wing.lean()[1]:.0f} N on "
                "its magnet (calculated). Swung in, the wings stand 13 mm behind the folded deck (7.4 mm at worst)"
            ),
            tolerance_ref="TS-D03-06",
            fastener_ref="FJ-D03-05",
            verification_note=(
                "Swing the wings in, in either order, and fold the deck by hand: nothing may touch. Then swing one wing out and "
                "unlatch the deck: it must stay down. Latch it again before that wing goes back in, because an unlatched deck "
                "comes up by itself as soon as both wings are clear."
            ),
        ),
    ]

    pre_power_safety_gates = [
        {
            "gate_id": "PPG-D03-01",
            "title": "16 in Structural Wall-Stud French-Cleat Anchor Verification",
            "instrument": "Electronic stud finder + calibrated torque wrench (14.0 N*m)",
            "check_procedure": "Confirm all 8x M8x75 lag bolts engage solid wood framing studs at 406.4 mm centers (never hollow drywall) and upper/lower cleats seat flush.",
            "pass_criterion": "All 8 lag bolts seated at 14.0 N*m in verified structural studs with zero drywall deflection.",
        },
        {
            "gate_id": "PPG-D03-02",
            "title": "AC Mains Isolation & Upper-Cabinet Barrier Check (Unplugged)",
            "instrument": "True-RMS multimeter (continuity & Megaohm range)",
            "check_procedure": "With GFCI cord unplugged, verify clear polycarbonate barrier over TB1, > 10 MOhm between TB1 AC pins and TB2/TB3/TB4 24 V SELV rails.",
            "pass_criterion": "Open circuit (> 10 MOhm) between mains AC and all 24 V SELV terminals.",
        },
        {
            "gate_id": "PPG-D03-03",
            "title": "Dual-Channel OCC1, PAW1 and STOW1 Open-on-Trip Check",
            "instrument": (
                "Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, "
                f"for PAW1 at {_pair_text(wiring_harness, 'PAW1', 'CH1_NC_IN', 'CH1_NC_OUT')} "
                f"and {_pair_text(wiring_harness, 'PAW1', 'CH2_NC_IN', 'CH2_NC_OUT')}, "
                f"and for STOW1 at {_pair_text(wiring_harness, 'STOW1', 'CH1_NC_IN', 'CH1_NC_OUT')}, "
                f"{_pair_text(wiring_harness, 'STOW1', 'CH2_NC_IN', 'CH2_NC_OUT')}, "
                f"{_pair_text(wiring_harness, 'STOW1', 'AUX_NC_IN', 'AUX_NC_OUT')} "
                f"and {_pair_text(wiring_harness, 'STOW1', 'AUX_NO_IN', 'AUX_NO_OUT')}"
            ),
            "check_procedure": _occupancy_check(
                "d03",
                ", trigger the apron and the E-stop (PAW1), and lift the deck 10 mm (STOW1)",
                no_pair=_pair_text(wiring_harness, "STOW1", "AUX_NO_IN", "AUX_NO_OUT"),
            ),
            "pass_criterion": (
                "Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm). "
                "Lifting the deck 10 mm opens STOW1:AUX_NC (> 1 kOhm landed at TB2; > 1 MOhm with its TB2 wires lifted) "
                "and closes STOW1:AUX_NO (< 1.0 Ohm), telling MCU1 the deck state as a complementary pair."
            ),
        },
        {
            "gate_id": "PPG-D03-04",
            "title": "Isolated TB4:3/4 40 C Mechanical TFUSE1 Series Proof",
            "instrument": "Multimeter continuity across TB4:3 -> TFUSE1 -> TB4:4 -> MIST_V:+24V",
            "check_procedure": "Disconnect TFUSE1:OUT spade and verify infinite resistance (OL) between TB4:3 and TB4:4/MIST_V:+24V (zero bypass jumper).",
            "pass_criterion": "Removing TFUSE1 completely isolates MIST_V heater/valve supply.",
        },
        {
            "gate_id": "PPG-D03-05",
            "title": "Fuse Rating & Polarity Pre-Energization Audit",
            "instrument": "Visual inspection + multimeter ohm check across TB2/TB4",
            "check_procedure": "Verify F1=5A, F2=10A, F3=3A, F4=0.5A, F5=1A, F6=5A, F7=8A seated and > 100 Ohm between +24 V and 0 V rails.",
            "pass_criterion": "All 7 branch fuses match schedule and zero dead-short on +24 V SELV or DOM-ACT buses.",
        },
        _relay_gate("D03", wiring_harness),
        _mcu_gate("PPG-D03-07", wiring_harness),
    ]

    assembly_stages = [
        {
            "stage_num": 1,
            "stage_id": "STG-D03-01",
            "title": "16 in Wall-Stud French Cleats & 18 mm Sealed Baltic Birch Wall Cabinet",
            "dxf_plates": ["d03_french_cleat_wall_bar", "d03_wall_cabinet_side_panel"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D03-01"), _joint_ref(joints_by_id, "FJ-D03-04")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D03-04")],
            "instructions": [
                "Locate two solid structural wall studs on 406.4 mm (16 in) centers and lag-bolt both 6 mm 6061-T6 French cleats (d03_french_cleat_wall_bar.dxf) via FJ-D03-01 (8x M8x75 @ 14.0 N*m), confirming 24 mm slots center cleanly on stud framing (TS-D03-04, LK-D03-04).",
                "Assemble the 18 mm marine-sealed Baltic birch wall cabinet side panels (d03_wall_cabinet_side_panel.dxf) with brass threaded inserts using FJ-D03-04 (M6x20 @ 5.5 N*m).",
                "Hang cabinet carcass onto wall cleats and check that its face stands 280 mm from the wall.",
            ],
        },
        {
            "stage_num": 2,
            "stage_id": "STG-D03-02",
            "title": "Hinged 726 mm Fold-Deck Rails, Belt on Its Own Side Plates, Ø12 mm Pivot Shaft & Lift Springs",
            "dxf_plates": ["d03_fold_deck_side_rail", "d03_belt_side_plate"],
            "printable_parts": ["d03_fold_latch_detent_housing"],
            "fastener_joints": [_joint_ref(joints_by_id, j) for j in ("FJ-D03-02", "FJ-D03-03", "FJ-D03-07")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D03-02"), _stack_ref(stacks_by_id, "TS-D03-01")],
            "instructions": [
                "Press flanged SAE 841 bronze bushings into both 6 mm 6061-T6 d03_fold_deck_side_rail.dxf hinge bores at X=-58, Z=152 mm (28 mm from rear rail edge) and join the rails with the front bumper.",
                _fit_switches("d03", "FJ-D03-07", (1,), "inside the deck rails at their pairs of Ø5.5 mm holes", "25 x 25 x 5 mm and 20 mm long"),
                "Build the belt on its two side plates (d03_belt_side_plate.dxf): 6202-2RS rollers on Ø15 mm shafts, POM-C edge tracks, center support rib (220 mm clear span, SF=4.45x), both roller hoods, a 12 mm block over each deck switch, a 549 x 20 x 3 mm aluminum strip on the blocks along each side to cover the slot beside the belt, and 34 beveled TPE-birch slats, which close the loop with 1.8 mm of slack (<= 3.10 mm nom / <= 3.55 mm WC gap, TS-D03-01).",
                _seat_piece("belt"),
                "Screw the two 1.5 mm stainless clips to the bumper, 2.9 mm above the front ends of the belt side plates. They keep the belt in its seat while the deck folds.",
                "Fit the Ø12 mm hardened pivot shaft (0.015..0.065 mm WC fit, TS-D03-02) through both deck rails, the rear hood's two cheeks and both fixed hinge brackets, secured via FJ-D03-02 at 12.0 N*m. With the deck down, it must not touch the cheeks.",
                "Mount twin 300 N pull-type gas springs (STRUT1) on outboard Y=+/-320 mm M8 ball studs, rod end at the deck, using FJ-D03-03 at 10.0 N*m (LK-D03-01). Ordinary push-type struts would hold the deck down. Then bolt both d03_fold_latch_detent_housing guides (LK-D03-03).",
            ],
        },
        {
            "stage_num": 3,
            "stage_id": "STG-D03-03",
            "title": "Rear Potty Dock Relief Grate, Rotary Drum & Compact Mist-Rinse Manifold",
            "dxf_plates": ["d03_dock_tray", "d03_relief_grate_compact"],
            "printable_parts": ["d03_compact_mist_nozzle_block"],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                _fit_switches("d03", "FJ-D03-07", (0,), "inside the fixed rails, centred at X=-335 and X=-145 mm with the ledge 30.5 mm below the tray", "25 x 25 x 5 mm and 22 mm long"),
                "Seat the 24 V rotary odor-drum gearmotor (GATE_M) and sealed slide-out waste/urine cassette beneath the grate.",
                "Mount d03_compact_mist_nozzle_block (5-port teardrop gallery, zero supports) with 40 C mechanical bimetallic TFUSE1 thermally bonded to the compact mist heater block.",
                _weld_tray("d03"),
                "Lay the 3 mm 304 SS relief grate (d03_relief_grate_compact.dxf) on four dowels in the tray and screw the cowl to the tray's front edge. Together they are the potty dock.",
                _seat_piece("potty dock"),
            ],
        },
        {
            "stage_num": 4,
            "stage_id": "STG-D03-04",
            "title": "Upper Cabinet 40 CFM Vertical Carbon Tower & Ø190 mm Radial Impeller",
            "dxf_plates": ["d03_carbon_tower_baffle"],
            "printable_parts": ["d03_40cfm_radial_impeller_190mm"],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D03-05")],
            "instructions": [
                "Fasten d03_carbon_tower_baffle.dxf (Ø204 mm intake port) across the upper cabinet vertical scrubber plenum with closed-cell EPDM perimeter seal.",
                "Mount the PETG-CF d03_40cfm_radial_impeller_190mm onto the 24 V brushless blower shaft and spin by hand to verify 7.00 mm radial tip clearance (6.05..7.95 mm WC, TS-D03-05).",
                "Install the 1.4 kg refillable vertical activated-carbon canister (280 x 200 x 52 mm, 0.154 s EBCT, 0.477 m/s relief-grate draw).",
            ],
        },
        {
            "stage_num": 5,
            "stage_id": "STG-D03-05",
            "title": "STOW1 Positive-Opening Hinge Cam & Swing-In Splash Wings",
            "dxf_plates": ["d03_splash_pane_and_wing"],
            "printable_parts": ["d03_stow_interlock_cam_bracket"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D03-05"), _joint_ref(joints_by_id, "FJ-D03-06")],
            "tolerance_checks": [
                _stack_ref(stacks_by_id, "TS-D03-03"), _stack_ref(stacks_by_id, "TS-D03-06"), _stack_ref(stacks_by_id, "TS-D03-07"),
            ],
            "instructions": [
                "Bolt d03_stow_interlock_cam_bracket to the hinge pivot gusset and adjust the positive-opening dual-NC STOW1 switch for 2.80 mm nominal overtravel when floor-latched (1.90..3.70 mm WC, TS-D03-03; LK-D03-02).",
                "Lower each splash-pane frame's post 70 mm into its slot in the fixed rail, cross-bolt it with FJ-D03-06 at 12.0 N*m and screw its top rail to the cabinet face. Fold the deck by hand to 88 deg: both rails must meet their rubber buffers together, and the deck must clear the fixed rails, the cowl, the hinge cables and the lift springs.",
                "Cut each 740 x 500 mm polycarbonate sheet (d03_splash_pane_and_wing.dxf) along its 3 mm slot. Fix the rear pane to its frame on 1 mm EPDM tape, 2.5 mm from the cabinet. Screw the edge tubes along the outside of the wing's bottom and front edges.",
                "Join pane and wing with the 450 mm piano hinge on the inside, using FJ-D03-05 at 1.5 N*m, with the 20 x 3 mm backing strip behind the wing's leaf. The wing's bottom edge must clear the fixed rail by 3.0 to 4.0 mm (TS-D03-07).",
                "Screw the hinge flap to the potty dock's cowl, level with the relief grate. It has to rest on the deck's rounded nose, carry a paw across the groove, bend up as the deck folds and drop flat again by itself.",
                "Bolt the wing stops and glue the soft edge strips to the deck rails. Then check both wings and the fold (LK-D03-05, TS-D03-06).",
            ],
        },
        {
            "stage_num": 6,
            "stage_id": "STG-D03-06",
            "title": f"Upper Cabinet IP54 DIN Rail (TB1-TB4), 192 W SELV PSU & {len(wiring_harness)}-Wire Harness",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Mount IP54 electrical sub-bay in upper wall cabinet above the mist-rinse splash plane with TB1 (barriered AC), TB2 (24 V SELV/LPS), TB3 (red STO), TB4 (sky-blue DOM-ACT), 192 W IEC Class II PSU, KEST1, KSAFE1, KCMD1 and KCMD2.",
                "Mount the PAW1 E-stop button on the outside of a cabinet side panel, clear of the folded deck, and RST1 where the whole deck is in view, with LED1 beside it.",
                "Wire the eight deck switches in series: one contact of each between TB3:1 and TB3:2, the other between TB3:4 and TB3:5.",
                _set_switches("d03"),
                f"Terminate all {len(wiring_harness)} UL 1015/2464 wires (W-D03-01..{wiring_harness[-1]['wire_id']}) with ferrules and perform 20 N tug tests, keeping every TB3 safety loop isolated from MCU1 (TB2:{_mcu_terminals(wiring_harness)}) and TFUSE1 isolated across TB4:3/4.",
                f"Route the eight STOW1 hinge wires (W-D03-{', '.join(w['wire_id'][-2:] for w in wiring_harness if 'STOW1' in (w['from_component'], w['to_component']))[:-4]} and {[w['wire_id'][-2:] for w in wiring_harness if 'STOW1' in (w['from_component'], w['to_component'])][-1]}) and the cable from the belt's four deck switches with generous bend radius (> 8x cable OD) clear of the Ø12 mm pivot shaft pinch zone.",
            ],
        },
        {
            "stage_num": 7,
            "stage_id": "STG-D03-07",
            "title": "Pre-Power Multimeter Gates (PPG-D03-01..07) & Unmanned CTP-01..CTP-06",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "With AC cord unplugged, pass all 7 Pre-Power Safety Gates (PPG-D03-01 through PPG-D03-07) including 16 in wall-stud anchor verification.",
                "Energize via GFCI outlet only after qualified owner review; verify 24.0 V on TB2:1 and 0.0 V on TB4 until RST1 is pressed and let go, then 0.0 V on TB4 whenever 5.0 kg ballast sits on deck, PAW1/E-stop trips OR the deck unlatches.",
                PRESS_CORNERS,
                "Execute unmanned CTP-01 through CTP-06 using docs/D03_SHOP_CHECKLIST.md (strictly <= 26 kg small/medium envelope, 39.0 kg proof load, zero live dogs).",
            ],
        },
    ]

    return {
        "schema": BUILD_MANUAL_SCHEMA,
        "schema_version": 1,
        "machine_id": "d03",
        "code": "D03",
        "display_name": pack["display_name"],
        "cad_revision": pack["cad_revision"],
        "power_architecture": "120 V AC GFCI -> 5 A fuse -> IEC Class II 24 V DC 8 A (192 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel OCC1/STOW1 Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1",
        "mains_safety_warning": "QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and wall-stud French-cleat anchors carry structural load—both require qualified review before energization or loading. All deck/dock circuits run strictly at <= 24 V DC SELV.",
        "diagram_svg_path": "docs/manuals/d03_harness_diagram.svg",
        "manual_md_path": "docs/D03_BUILD_AND_WIRING_MANUAL.md",
        "shop_checklist_md_path": "docs/D03_SHOP_CHECKLIST.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "source_artifacts": {
            "sub_bom": "machines/d03/sub-bom.json",
            "safety_wiring": "machines/d03/safety-wiring.json",
            "dxf_pack": "machines/d03/dxf-pack.json",
            "bench_pack": "machines/d03/bench-prototype-pack.json",
            "printable_stl_pack": "machines/printable-stl-pack.json",
            "ctp_template": "bench_logs/d03_ctp_template.json",
            "dxf_plate_ids": [p["plate_id"] for p in dxf["plates"]],
            "printable_part_names": printables,
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "safety_net_count": len(safety["nets"]),
        },
        "electrical_wire_count": len(wiring_harness),
        "terminal_blocks": terminal_blocks,
        "wiring_harness": wiring_harness,
        "mechanical_linkages": mechanical_linkages,
        "pre_power_safety_gates": pre_power_safety_gates,
        "assembly_stages": assembly_stages,
        "shop_checklist": _build_shop_checklist_data("d03", intake),
    }


def _build_d05_manual(ctx: dict[str, Any]) -> dict[str, Any]:
    pack = ctx["packs_all"]["d05"]
    safety = ctx["safety_all"]["d05"]
    dxf = ctx["dxf_all"]["d05"]
    sub_bom = ctx["sub_boms"]["d05"]
    printables = [p["part_name"] for p in ctx["printables"]["parts"] if p["machine_id"] == "d05"]
    intake = ctx["intake_templates"]["d05"]

    joints_by_id = {j["joint_id"]: j for j in pack["fastener_joints"]}
    stacks_by_id = {s["stack_id"]: s for s in pack["tolerance_stackups"]}

    mechanical_linkages = [
        _linkage(
            linkage_id="LK-D05-01",
            net_id="NET-D05-K1",
            from_component="PAW_DRV",
            to_component="EDDY1",
            mechanism="Dog-paced curved walking slats drive front Ø68 mm aluminum roller stepped hub (Ø15->Ø20 mm) bolted to Ø190 x 6 mm C110 copper flywheel",
            preload_or_clearance="0.000..+0.036 mm H7 6202-2RS bearing slip fit inside flanged steel sleeves; zero belt motor",
            tolerance_ref="TS-D05-02",
            fastener_ref="FJ-D05-03",
            verification_note="Spin deck by hand; slats coast smoothly (~42 dBA) and stop immediately when push ceases.",
        ),
        _linkage(
            linkage_id="LK-D05-02",
            net_id="NET-D05-K1",
            from_component="EDDY1",
            to_component="EDDY1",
            mechanism="Dual-Halbach neodymium magnet caliper (d05_eddy_caliper_magnet_carrier) straddling C110 copper disc with thumb-screw drag adjuster",
            preload_or_clearance="2.00 mm nominal per-side air gap (1.60..2.40 mm WC); zero mechanical rub",
            tolerance_ref="TS-D05-03",
            fastener_ref="FJ-D05-03",
            verification_note="Verify 1.6 mm feeler passes freely on both copper faces across full 360 deg rotation.",
        ),
        _linkage(
            linkage_id="LK-D05-03",
            net_id="NET-D05-M1",
            from_component="PAW_DRV",
            to_component="WT_SPR",
            mechanism="4x 25 N stainless compression springs under curved walking deck rail frame sensing canine occupancy mechanically",
            preload_or_clearance="100 N total spring stack preload; deflects deck yoke cleanly under >= 4.0 kg (5.0 kg CTP-01 ballast)",
            tolerance_ref="TS-D05-04",
            fastener_ref="FJ-D05-01",
            verification_note="Confirm full deck rebound to unloaded stop when 5.0 kg ballast is lifted.",
        ),
        _linkage(
            linkage_id="LK-D05-04",
            net_id="NET-D05-M2",
            from_component="WT_SPR",
            to_component="CAM_LCK",
            mechanism="Deck deflection pushrod pivots POM-C mechanical latch cam (10 mm CNC plate or 14 mm FDM prototype w/ +4 mm clevis spacer) on flanged bronze bushing",
            preload_or_clearance="Free pivot clearance 0.15 mm on M6 shoulder bolt; zero binding across 12 deg engagement arc",
            tolerance_ref="TS-D05-04",
            fastener_ref="FJ-D05-04",
            verification_note="Verify latch drops smoothly into engagement under 5.0 kg deck ballast and retracts cleanly unloaded.",
        ),
        _linkage(
            linkage_id="LK-D05-05",
            net_id="NET-D05-M3",
            from_component="CAM_LCK",
            to_component="PEDAL1",
            mechanism="16 mm-neck POM-C latch hook positively engages keyed Ø90 mm (r=45 mm) steel stop collar on continuous Ø18 mm rotary pedal shaft at Z=152 mm",
            preload_or_clearance="9.00 mm nominal radial cam overlap (7.60..10.40 mm WC); resists 150 N foot abuse (13.8x shear SF)",
            tolerance_ref="TS-D05-04",
            fastener_ref="FJ-D05-04",
            verification_note="Under 5.0 kg ballast, apply 150 N via pedal_abuse_load_adapter; drum rotation must stay <= 1.0 deg (CTP-01).",
        ),
        _linkage(
            linkage_id="LK-D05-06",
            net_id="NET-D05-W1",
            from_component="PEDAL1",
            to_component="DRUM1",
            mechanism="Outboard 8 mm 6061-T6 foot-pedal crank arm (d05_pedal_crank_arm.dxf) keyed to continuous Ø18 mm shaft rotating rear odor drum",
            preload_or_clearance="Outboard treadle clears 18 mm inset birch cheek within <= 680 mm doorway width (68 mm margin)",
            tolerance_ref="TS-D05-06",
            fastener_ref="FJ-D05-04",
            verification_note="With deck unloaded, confirm smooth 90 deg manual pedal dump stroke with zero cheek scrape.",
        ),
        _linkage(
            linkage_id="LK-D05-07",
            net_id="NET-D05-W1",
            from_component="DRUM1",
            to_component="DRUM1",
            mechanism="Dual stainless torsion return springs closing rotary waste drum flush against 6 mm Shore-50A EPDM D-profile perimeter gasket",
            preload_or_clearance="2.20 mm nominal EPDM compression (36.7%; 1.45..2.95 mm WC); <= 0.5 s snapback on release",
            tolerance_ref="TS-D05-05",
            fastener_ref="FJ-D05-05",
            verification_note="Release pedal from full stroke; confirm <= 0.5 s return and uniform EPDM pinch on paper strip (CTP-03).",
        ),
        _linkage(
            linkage_id="LK-D05-08",
            net_id="NET-D05-W2",
            from_component="DRUM1",
            to_component="CHAR1",
            mechanism="Sealed waste drop chute into HDPE charcoal bin paired with 35 mm water-head gravity urine U-trap siphon and tool-free 0.9 kg charcoal chimney",
            preload_or_clearance="35.0 mm nominal water seal (343.2 Pa barrier, >= 30 mm CTP-05 min); 0 W / 0 CFM passive diffusion",
            tolerance_ref="TS-D05-05",
            fastener_ref="FJ-D05-05",
            verification_note="Prime urine siphon with 150 mL water, measure >= 30 mm seal head, and lift/reseat charcoal cassette tool-free.",
        ),
    ]

    pre_power_safety_gates = [
        {
            "gate_id": "PPG-D05-01",
            "title": "Zero-Electronics / 0 W Configuration Confirmation",
            "instrument": "Visual inspection across entire chassis",
            "check_procedure": "Confirm zero mains cords, zero batteries, zero electrical wires, zero motors, and zero heaters exist on unit.",
            "pass_criterion": "0 electrical wires and 0 W power draw confirmed.",
        },
        {
            "gate_id": "PPG-D05-02",
            "title": "Ventilated Flywheel Shroud & Pinch-Guard Clearance Audit",
            "instrument": "12 mm probe spine (paw_pinch_go_nogo_gauge) + visual check",
            "check_procedure": "Confirm ventilated mesh flywheel guard is bolted solid clear of front stanchion (X=712 vs 596) and probe cannot touch copper disc or rollers.",
            "pass_criterion": "Zero exposed roller or flywheel nip points; open mesh preserves vented h=38 W/m^2K cooling.",
        },
        {
            "gate_id": "PPG-D05-03",
            "title": "Keyed Ø90 mm Stop Collar & Latch Neck Inspection",
            "instrument": "Vernier caliper + feeler gauge",
            "check_procedure": "Verify stop-collar keyway set screws seated with threadlocker, latch neck >= 14.0 mm (16 mm Rev B), and radial overlap >= 7.6 mm under 5.0 kg ballast.",
            "pass_criterion": "Positive mechanical lockout verified before applying 150 N pedal test load.",
        },
        {
            "gate_id": "PPG-D05-04",
            "title": "Marine Varnish Seal & Drip-Tray Seam Check",
            "instrument": "Visual inspection + food-safe silicone bead check",
            "check_procedure": "Inspect all 18 mm Baltic birch edges around rear relief grate and drip tray for continuous marine polyurethane + silicone perimeter bead.",
            "pass_criterion": "Zero unsealed exposed end-grain near washdown / urine drainage zone.",
        },
    ]

    assembly_stages = [
        {
            "stage_num": 1,
            "stage_id": "STG-D05-01",
            "title": "Sealed 18 mm Baltic Birch Cheeks, Crossbars & Rev C Transverse Rail Tie-Bars",
            "dxf_plates": ["d05_birch_side_cheek"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D05-01")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D05-06")],
            "instructions": [
                "Inspect both CNC 18 mm marine-sealed Baltic birch side cheeks (d05_birch_side_cheek.dxf) for Ø42 mm flanged-sleeve bores at 772.0 mm spacing (Y=+49 / Z=169) and Ø28 mm rotary bore (Y=+32 / Z=152).",
                "Install brass M6 threaded wood inserts and bolt cheeks to floor crossbars, timber guide arch, and Rev C transverse rail tie-bars (544 mm span at X=-125, +545, Z=174 mm with front Z=180..198 mm riser pedestals seating rising rails) via FJ-D05-01 at 4.5 N*m.",
                "Verify total assembled chassis width <= 680 mm (68 mm doorway pass-through margin, TS-D05-06).",
            ],
        },
        {
            "stage_num": 2,
            "stage_id": "STG-D05-02",
            "title": "Flanged Steel H7 Bearing Sleeves (6202-2RS) & Curved Under-Slat POM-C Glide Rails",
            "dxf_plates": [],
            "printable_parts": ["d05_curved_glide_rail_segment"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D05-02")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D05-02")],
            "instructions": [
                "Bolt flanged steel H7 sleeves into the Ø42 mm birch counterbores using FJ-D05-02 M5x25 bolts + oversized backing washers + nylocs at 3.5 N*m.",
                "Slip-fit 6202-2RS ABEC-5 low-noise bearings into the steel H7 bores (0.000..+0.036 mm fit, isolated from birch moisture swell, TS-D05-02).",
                "Mount the 6x d05_curved_glide_rail_segment units along Y=+/-90 mm bolted to the Rev C Z=174 mm tie-bars (180 mm clear slat span, SF=3.77x).",
            ],
        },
        {
            "stage_num": 3,
            "stage_id": "STG-D05-03",
            "title": "Curved Elastomer Walking Slats & C110 Copper Eddy-Current Flywheel Hub",
            "dxf_plates": ["d05_eddy_flywheel_disc"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D05-03")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D05-01")],
            "instructions": [
                "Seat front/rear Ø68 mm passive aluminum drum rollers (stepped Ø15->Ø20 mm front hub) and wrap the 42 curved TPE-over-birch walking slats, which close the loop with 6.4 mm of slack.",
                "Check inter-slat spacing along the entire curved deck with the stepped gauge (<= 3.5 mm nominal, <= 3.90 mm WC, TS-D05-01).",
                "Bolt the Ø190 x 6 mm vented C110 copper flywheel (d05_eddy_flywheel_disc.dxf) to the front roller hub flange using FJ-D05-03 M5x16 socket caps + medium threadlocker at 4.0 N*m (LK-D05-01).",
            ],
        },
        {
            "stage_num": 4,
            "stage_id": "STG-D05-04",
            "title": "Dual-Halbach Magnet Caliper 2.0 mm Air-Gap Calibration & Ventilated Shroud",
            "dxf_plates": [],
            "printable_parts": ["d05_eddy_caliper_magnet_carrier"],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D05-03")],
            "instructions": [
                "Seat opposing neodymium magnet blocks into d05_eddy_caliper_magnet_carrier (verify attracting N-S polarity across the 10.0 mm yoke gap before clamping).",
                "Shim caliper symmetrically across the 6 mm copper disc to set 2.00 mm nominal per-side air gap (1.60..2.40 mm WC, TS-D05-03; LK-D05-02) and confirm zero scrape over 10 full turns.",
                "Install the ventilated slotted flywheel shroud clear of the front stanchion; never block ventilation slots (required to hold <= 45 C during 20 min CTP-06 spin).",
            ],
        },
        {
            "stage_num": 5,
            "stage_id": "STG-D05-05",
            "title": "25 N Deck-Weight Springs, Keyed Ø90 mm Stop Collar & POM-C Latch Cam Rigging",
            "dxf_plates": ["d05_weight_interlock_latch", "d05_pedal_crank_arm"],
            "printable_parts": ["d05_weight_interlock_latch_14mm"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D05-04")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D05-04")],
            "instructions": [
                "Install the 4x 25 N compression deck-weight springs (LK-D05-03) and route the continuous Ø18 mm rotary shaft through both birch cheeks at Z=152 mm with the keyed Ø90 mm steel stop collar aligned to the latch plane.",
                "Mount the POM-C interlock latch cam (10 mm CNC d05_weight_interlock_latch.dxf or 14 mm FDM d05_weight_interlock_latch_14mm with +4.0 mm clevis spacer stack) and outboard 6061 crank arm (d05_pedal_crank_arm.dxf) via FJ-D05-04 M6 shoulder bolts + bronze bushings at 4.2 N*m.",
                "Place 5.0 kg dummy ballast on deck and verify >= 7.60 mm (9.00 mm nominal, TS-D05-04) positive hook engagement on the Ø90 mm stop collar (LK-D05-04/05).",
            ],
        },
        {
            "stage_num": 6,
            "stage_id": "STG-D05-06",
            "title": "Spring-Closed EPDM Rotary Odor Drum, Gravity Siphon & Passive Charcoal Chimney",
            "dxf_plates": [],
            "printable_parts": ["d05_charcoal_chimney_cartridge"],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D05-05")],
            "instructions": [
                "Bond 6 mm Shore-50A EPDM D-profile seal around the rotary odor drum seat, wind dual stainless torsion return springs, and verify 2.20 mm (36.7%) compression and <= 0.5 s fail-closed return (TS-D05-05; LK-D05-06/07).",
                "Install slide-out charcoal drop bin, prime the gravity urine U-trap siphon (>= 35 mm water head), and drop in the filled 0.9 kg d05_charcoal_chimney_cartridge (LK-D05-08).",
                "Mount the manual T-handle squeegee wash cassette on rear drip-tray rails.",
            ],
        },
        {
            "stage_num": 7,
            "stage_id": "STG-D05-07",
            "title": "Rear Relief Grate, 590 mm Splash Shields & Unmanned CTP-01..CTP-06 Qualification",
            "dxf_plates": ["d05_grate_support_frame", "d05_splash_guard_panel"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D05-05")],
            "tolerance_checks": [],
            "instructions": [
                "Seat the 3 mm 304 SS slotted rear relief grate (d05_grate_support_frame.dxf) on alignment dowels and fasten both 590 mm polycarbonate splash guards (d05_splash_guard_panel.dxf) with EPDM washers via FJ-D05-05 at 2.8 N*m.",
                "Pass all 4 Pre-Test Mechanical Safety Gates (PPG-D05-01 through PPG-D05-04).",
                "Execute unmanned CTP-01 through CTP-06 using docs/D05_SHOP_CHECKLIST.md and grade via python3 -m dog_machines.bench_intake --grade (zero live dogs).",
            ],
        },
    ]

    return {
        "schema": BUILD_MANUAL_SCHEMA,
        "schema_version": 1,
        "machine_id": "d05",
        "code": "D05",
        "display_name": pack["display_name"],
        "cad_revision": pack["cad_revision"],
        "power_architecture": "0 W Zero-Electronics Pure Mechanical Architecture (Dog-Paced Curved Slat-Mill + C110 Copper Eddy Brake + Deck-Weight POM-C Stop-Collar Lockout)",
        "mains_safety_warning": "ZERO ELECTRICAL CIRCUITS (0 V, 0 W): No mains wiring, batteries, or motors exist on D05. Mechanical pinch, torsion-spring snapback, and 67.5 kg deadweight handling still require eye/hand protection and human review.",
        "diagram_svg_path": "docs/manuals/d05_linkage_diagram.svg",
        "manual_md_path": "docs/D05_BUILD_AND_WIRING_MANUAL.md",
        "shop_checklist_md_path": "docs/D05_SHOP_CHECKLIST.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "source_artifacts": {
            "sub_bom": "machines/d05/sub-bom.json",
            "safety_wiring": "machines/d05/safety-wiring.json",
            "dxf_pack": "machines/d05/dxf-pack.json",
            "bench_pack": "machines/d05/bench-prototype-pack.json",
            "printable_stl_pack": "machines/printable-stl-pack.json",
            "ctp_template": "bench_logs/d05_ctp_template.json",
            "dxf_plate_ids": [p["plate_id"] for p in dxf["plates"]],
            "printable_part_names": printables,
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "safety_net_count": len(safety["nets"]),
        },
        "electrical_wire_count": 0,
        "terminal_blocks": [],
        "wiring_harness": [],
        "mechanical_linkages": mechanical_linkages,
        "pre_power_safety_gates": pre_power_safety_gates,
        "assembly_stages": assembly_stages,
        "shop_checklist": _build_shop_checklist_data("d05", intake),
    }


def _build_d04_manual(ctx: dict[str, Any]) -> dict[str, Any]:
    pack = ctx["packs_all"]["d04"]
    safety = ctx["safety_all"]["d04"]
    dxf = ctx["dxf_all"]["d04"]
    sub_bom = ctx["sub_boms"]["d04"]
    printables = [p["part_name"] for p in ctx["printables"]["parts"] if p["machine_id"] == "d04"]
    intake = ctx["intake_templates"]["d04"]

    joints_by_id = {j["joint_id"]: j for j in pack["fastener_joints"]}
    stacks_by_id = {s["stack_id"]: s for s in pack["tolerance_stackups"]}

    terminal_blocks = [
        {
            "block_id": "TB1",
            "title": "Isolated Mains AC Input Strip (IP54 Barriered, Qualified Review Required)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "120 V AC GFCI-protected upstream only -> F1 6 A DIN fuse holder -> IEC Class II 288 W PSU",
            "color_code": "Gray / Barriered AC Cover",
            "terminals": [
                {"terminal": "TB1:1", "signal": "AC-L (via F1 6 A DIN fuse holder)", "connected_wires": ["W-D04-01"]},
                {"terminal": "TB1:2", "signal": "AC-N (return to GFCI cord)", "connected_wires": ["W-D04-02"]},
            ],
        },
        {
            "block_id": "TB2",
            "title": "24 V DC SELV Bus, 80 CFM HEPA+Carbon Turret, Relay Supplies & 5 V LPS Logic (TB2:14 is live only while KEST1 is closed)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "24 V DC SELV (UL 62368-1 ES1, 12 A / 288 W max) + isolated < 100 VA UL Class 2 / LPS 5 V buck",
            "color_code": "Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS)",
            "terminals": [
                {"terminal": "TB2:1", "signal": "+24 V Main Power Bus (via F2 15 A DIN fuse, 14 AWG)", "connected_wires": ["W-D04-03"]},
                {"terminal": "TB2:2", "signal": "0 V SELV Star-Point Bus (14 AWG trunk from TB4:0V bar)", "connected_wires": ["W-D04-04"]},
                {"terminal": "TB2:3", "signal": "+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)", "connected_wires": ["W-D04-05"]},
                {"terminal": "TB2:4", "signal": "0 V KSAFE1 Relay Coil Return A2", "connected_wires": ["W-D04-06"]},
                {"terminal": "TB2:5", "signal": "+24 V Continuous 80 CFM Rooftop HEPA+Carbon Turret (via F3 4 A)", "connected_wires": ["W-D04-07"]},
                {"terminal": "TB2:6", "signal": "0 V Continuous Turret Blower Return", "connected_wires": ["W-D04-08"]},
                {"terminal": "TB2:7", "signal": "+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 0.5 A)", "connected_wires": ["W-D04-20"]},
                {"terminal": "TB2:8", "signal": "0 V Isolated 5 V LPS Buck Return", "connected_wires": ["W-D04-21"]},
                {"terminal": "TB2:9", "signal": "Isolated Optocoupled MCU1 -> GATE_M EN Signal Pair (non-safety)", "connected_wires": ["W-D04-22"]},
            ],
        },
        {
            "block_id": "TB3",
            "title": "Safety Loop Strip (KSAFE1: OCC1 + KEST1 | KEST1: PORT1 + RST1)",
            "domain_id": "DOM-STO",
            "voltage_rating": "24 V DC cross-fault monitored dual-channel NC safety loop (strictly isolated from MCU1)",
            "color_code": "Crimson / Safety Red",
            "terminals": [
                {"terminal": "TB3:1", "signal": "STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)", "connected_wires": ["W-D04-09"]},
                {"terminal": "TB3:2", "signal": "STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)", "connected_wires": ["W-D04-10"]},
                {"terminal": "TB3:3", "signal": "STO Ch1 Monitor Return (KEST1:24 -> KSAFE1:S12)", "connected_wires": ["W-D04-11"]},
                {"terminal": "TB3:4", "signal": "STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)", "connected_wires": ["W-D04-12"]},
                {"terminal": "TB3:5", "signal": "STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)", "connected_wires": ["W-D04-13"]},
                {"terminal": "TB3:6", "signal": "STO Ch2 Monitor Return (KEST1:34 -> KSAFE1:S22)", "connected_wires": ["W-D04-14"]},
            ],
        },
        {
            "block_id": "TB4",
            "title": "KSAFE1-Switched Rotary Drum & Isolated TFUSE1 Wall/Grate Rinse Bus (DOM-ACT)",
            "domain_id": "DOM-ACT",
            "voltage_rating": "24 V DC SELV switched upstream by KSAFE1 NO contacts (0 V when OCC1 or PORT1 opens)",
            "color_code": "Sky Blue (+24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V Bridged)",
            "terminals": [
                {"terminal": "TB4:1", "signal": "Switched Booth Rotary Drum Motor +24 V (via F6 5 A DIN fuse)", "connected_wires": ["W-D04-15"]},
                {"terminal": "TB4:2", "signal": "Booth Rotary Drum Motor 0 V Return (bridged to TB4 0 V bar)", "connected_wires": ["W-D04-16"]},
                {"terminal": "TB4:3", "signal": "Switched Wall/Grate Wash Feed Upstream of TFUSE1 ONLY (via F7 10 A)", "connected_wires": ["W-D04-17"]},
                {"terminal": "TB4:4", "signal": "Thermal-Gated Wash Supply Strictly Downstream of TFUSE1:OUT", "connected_wires": ["W-D04-18"]},
                {"terminal": "TB4:5", "signal": "Wall/Grate Wash Heater & Valve 0 V Return (bridged to TB4 0 V bar)", "connected_wires": ["W-D04-19"]},
            ],
        },
    ]

    wiring_harness = [
        _wire(wire_id="W-D04-01", net_id="NET-D04-PWR", from_component="AC_GFCI", from_terminal="L", via_terminal_block="TB1:1", to_component="PSU1", to_terminal="AC_L", awg=16, circuit_max_current_a=2.80, fuse_id="F1", fuse_rating_a=6.0, insulation_color="Black (AC Hot)", termination="Insulated bootlace ferrule", routing_note="Barriered AC channel in lower plinth IP54 bay; qualified review required"),
        _wire(wire_id="W-D04-02", net_id="NET-D04-PWR", from_component="PSU1", from_terminal="AC_N", via_terminal_block="TB1:2", to_component="AC_GFCI", to_terminal="N", awg=16, circuit_max_current_a=2.80, fuse_id="F1", fuse_rating_a=6.0, insulation_color="White (AC Neutral)", termination="Insulated bootlace ferrule", routing_note="Paired in strain-relieved rear bulkhead grommet"),
        _wire(wire_id="W-D04-03", net_id="NET-D04-PWR", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:1", to_component="KEST1", to_terminal="13", awg=14, circuit_max_current_a=10.00, fuse_id="F2", fuse_rating_a=15.0, insulation_color="Amber (+24 V SELV)", termination="Bootlace ferrule", routing_note="288 W SELV main feed via F2 15 A DIN fuse into KEST1, which carries every actuator. KEST1:13/14 needs two series contacts rated >= 12.5 A at 24 V DC"),
        _wire(wire_id="W-D04-04", net_id="NET-D04-PWR", from_component="TB4", from_terminal="0V_BAR", via_terminal_block="TB2:2", to_component="PSU1", to_terminal="0V", awg=14, circuit_max_current_a=10.00, fuse_id="F2", fuse_rating_a=15.0, insulation_color="Dark Blue (0 V SELV)", termination="Bootlace ferrule", routing_note="14 AWG star-point 0 V trunk from TB4 comb bar back to PSU1 0 V"),
        _wire(wire_id="W-D04-05", net_id="NET-D04-PWR", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:3", to_component="KSAFE1", to_terminal="A1", awg=20, circuit_max_current_a=0.30, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Amber/White (+24 V Coil)", termination="Bootlace ferrule", routing_note="Dedicated KSAFE1 A1 coil power via F5 1 A fuse (separate from S11/S21)"),
        _wire(wire_id="W-D04-06", net_id="NET-D04-PWR", from_component="KSAFE1", from_terminal="A2", via_terminal_block="TB2:4", to_component="PSU1", to_terminal="0V", awg=20, circuit_max_current_a=0.30, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Blue/White (0 V Coil)", termination="Bootlace ferrule", routing_note="Dedicated KSAFE1 A2 coil return"),
        _wire(wire_id="W-D04-07", net_id="NET-D04-FAN", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:5", to_component="FAN1", to_terminal="+24V", awg=18, circuit_max_current_a=2.00, fuse_id="F3", fuse_rating_a=4.0, insulation_color="Green (+24 V Turret Rail)", termination="Bootlace ferrule + IP65 plug", routing_note="Unswitched continuous 80 CFM rooftop HEPA+carbon turret blower feed (42 W)"),
        _wire(wire_id="W-D04-08", net_id="NET-D04-FAN", from_component="FAN1", from_terminal="0V", via_terminal_block="TB2:6", to_component="PSU1", to_terminal="0V", awg=18, circuit_max_current_a=2.00, fuse_id="F3", fuse_rating_a=4.0, insulation_color="Green/Black (0 V Turret)", termination="Bootlace ferrule + IP65 plug", routing_note="Continuous 80 CFM turret blower return"),
        _wire(wire_id="W-D04-09", net_id="NET-D04-OCC", from_component="KSAFE1", from_terminal="S11", via_terminal_block="TB3:1", to_component="OCC1", to_terminal="CH1_NC_IN", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red (STO Ch1)", termination="Bootlace ferrule + IP67 M8", routing_note="Dual-channel STO Ch1 pulse out to the deck switches + open-portal breakbeam"),
        _wire(wire_id="W-D04-10", net_id="NET-D04-OCC", from_component="OCC1", from_terminal="CH1_NC_OUT", via_terminal_block="TB3:2", to_component="KEST1", to_terminal="23", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Orange (STO Ch1 Mid)", termination="Bootlace ferrule", routing_note="Series Ch1 link from OCC1 into a KEST1 NO contact, so KSAFE1 opens whenever KEST1 is open"),
        _wire(wire_id="W-D04-11", net_id="NET-D04-EFEED1", from_component="KEST1", from_terminal="24", via_terminal_block="TB3:3", to_component="KSAFE1", to_terminal="S12", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/White (STO Ch1 Ret)", termination="Bootlace ferrule", routing_note="STO Ch1 monitor return strictly to KSAFE1:S12 (zero MCU1 tap)"),
        _wire(wire_id="W-D04-12", net_id="NET-D04-OCC", from_component="KSAFE1", from_terminal="S21", via_terminal_block="TB3:4", to_component="OCC1", to_terminal="CH2_NC_IN", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Black (STO Ch2)", termination="Bootlace ferrule + IP67 M8", routing_note="Independent STO Ch2 pulse out to redundant OCC1 Ch2 NC switch bank"),
        _wire(wire_id="W-D04-13", net_id="NET-D04-OCC", from_component="OCC1", from_terminal="CH2_NC_OUT", via_terminal_block="TB3:5", to_component="KEST1", to_terminal="33", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Yellow (STO Ch2 Mid)", termination="Bootlace ferrule", routing_note="Series Ch2 link from OCC1 Ch2 into a second KEST1 NO contact"),
        _wire(wire_id="W-D04-14", net_id="NET-D04-EFEED1", from_component="KEST1", from_terminal="34", via_terminal_block="TB3:6", to_component="KSAFE1", to_terminal="S22", awg=20, circuit_max_current_a=0.15, fuse_id="F5", fuse_rating_a=1.0, insulation_color="Red/Blue (STO Ch2 Ret)", termination="Bootlace ferrule", routing_note="STO Ch2 cross-fault monitored return to KSAFE1:S22"),
        _wire(wire_id="W-D04-15", net_id="NET-D04-ACT1", from_component="KSAFE1", from_terminal="14", via_terminal_block="TB4:1", to_component="GATE_M", to_terminal="+24V", awg=18, circuit_max_current_a=1.80, fuse_id="F6", fuse_rating_a=5.0, insulation_color="Sky Blue (Switched Gate)", termination="Bootlace ferrule + IP65 plug", routing_note="STO-gated 24 V booth rotary odor-drum gearmotor feed (38 W peak)"),
        _wire(wire_id="W-D04-16", net_id="NET-D04-ACT1", from_component="GATE_M", from_terminal="0V", via_terminal_block="TB4:2", to_component="TB4", to_terminal="0V_BAR", awg=18, circuit_max_current_a=1.80, fuse_id="F6", fuse_rating_a=5.0, insulation_color="Dark Blue (0 V Gate)", termination="Bootlace ferrule", routing_note="Booth rotary drum 0 V return to TB4 bridged 0 V comb bar"),
        _wire(wire_id="W-D04-17", net_id="NET-D04-THERM", from_component="KSAFE1", from_terminal="24", via_terminal_block="TB4:3", to_component="TFUSE1", to_terminal="IN", awg=16, circuit_max_current_a=7.50, fuse_id="F7", fuse_rating_a=10.0, insulation_color="Red/Sky (Switched Wash Pre-TFUSE)", termination="High-temp PTFE crimp ferrule", routing_note="Upstream of 40 C mechanical bimetallic TFUSE1 ONLY (disjoint from TB4:4)"),
        _wire(wire_id="W-D04-18", net_id="NET-D04-ACT2", from_component="TFUSE1", from_terminal="OUT", via_terminal_block="TB4:4", to_component="WASH_V", to_terminal="+24V", awg=16, circuit_max_current_a=7.50, fuse_id="F7", fuse_rating_a=10.0, insulation_color="Orange (Thermal-Protected Wash)", termination="High-temp PTFE crimp + IP67 plug", routing_note="Strictly downstream of TFUSE1:OUT on isolated TB4:4 feeding 171 W wall/grate wash + breeze"),
        _wire(wire_id="W-D04-19", net_id="NET-D04-ACT2", from_component="WASH_V", from_terminal="0V", via_terminal_block="TB4:5", to_component="TB4", to_terminal="0V_BAR", awg=16, circuit_max_current_a=7.50, fuse_id="F7", fuse_rating_a=10.0, insulation_color="Dark Blue (0 V Wash)", termination="High-temp PTFE crimp ferrule", routing_note="Wall/grate wash manifold 0 V return to TB4 bridged 0 V comb bar"),
        _wire(wire_id="W-D04-20", net_id="NET-D04-CMD", from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:7", to_component="MCU1", to_terminal="5V_BUCK_IN", awg=22, circuit_max_current_a=0.25, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Gray (+24V->5V LPS Buck)", termination="Bootlace ferrule", routing_note="Isolated < 100 VA UL Class 2 / LPS buck feed powering non-safety MCU1"),
        _wire(wire_id="W-D04-21", net_id="NET-D04-CMD", from_component="MCU1", from_terminal="5V_BUCK_0V", via_terminal_block="TB2:8", to_component="PSU1", to_terminal="0V", awg=22, circuit_max_current_a=0.25, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Gray/Black (0 V LPS Buck)", termination="Bootlace ferrule", routing_note="Isolated 5 V LPS buck return"),
        _wire(wire_id="W-D04-22", net_id="NET-D04-CMD", from_component="MCU1", from_terminal="OPTO_TX", via_terminal_block="TB2:9", to_component="GATE_M", to_terminal="EN", awg=22, circuit_max_current_a=0.05, fuse_id="F4", fuse_rating_a=0.5, insulation_color="Violet/White (Opto Non-Safety)", termination="Shielded twisted pair + ferrule", routing_note="Optocoupled non-safety phase enable to GATE_M; zero KSAFE1/TB3 access"),
    ]

    _add_relay_wires("D04", terminal_blocks, wiring_harness, estop_id="PORT1", more_commands=("WASH_V",), reports=("TEMP1", "LED1"))

    mechanical_linkages = [
        _linkage(
            linkage_id="LK-D04-01",
            net_id="NET-D04-PASS",
            from_component="FAN1",
            to_component="LOUV1",
            mechanism="Rooftop torsion-spring fail-open exhaust louver (LOUV1) mounted on twin d04_louver_fail_open_hinge_bracket clevises snapping 10->85 deg open on 80 CFM fan/AC power loss",
            preload_or_clearance="10.0 mm radial turret impeller clearance (TS-D04-04); <= 0.40 s spring fail-open time sustaining < 250 ppm CO2 passive stack vent",
            tolerance_ref="TS-D04-04",
            fastener_ref="FJ-D04-05",
            verification_note="Pull AC plug with turret running at 80 CFM; verify LOUV1 opens cleanly to 85 deg <= 0.40 s and open walk-in portal stays unobstructed (CTP-03).",
        ),
        _linkage(
            linkage_id="LK-D04-02",
            net_id="NET-D04-PASS",
            from_component="LOUV1",
            to_component="LOUV1",
            mechanism="Dual stainless torsion return springs on booth rotary odor drum snapping flush against 6 mm Shore-50A EPDM gasket when GATE_M de-energizes",
            preload_or_clearance="2.20 mm nominal EPDM compression (1.45..2.95 mm WC); <= 0.50 s fail-closed odor seal on AC loss",
            tolerance_ref="TS-D04-03",
            fastener_ref="FJ-D04-03",
            verification_note="Pull AC plug with rotary drum open 90 deg; verify drum snaps sealed <= 0.50 s and grips feeler uniformly (CTP-03).",
        ),
        _linkage(
            linkage_id="LK-D04-03",
            net_id="NET-D04-PASS",
            from_component="LOUV1",
            to_component="LOUV1",
            mechanism="Rev C twin curved under-slat POM-C glide rails (Y=+/-96.65 mm, 193.3 mm clear span) + Ø68 mm passive magnetic-braked drum rollers",
            preload_or_clearance="<= 3.50 mm nominal / <= 3.95 mm WC inter-slat gap across 43 continuous slats; lifts 48 kg 2g slat bending SF from 0.74x to 3.72x",
            tolerance_ref="TS-D04-01",
            fastener_ref="FJ-D04-02",
            verification_note="Verify 4.0 mm paw-pinch no-go blade is rejected across all 43 slats and tie-bars clear belt shrouds at Y=+/-293..307 mm (CTP-02).",
        ),
        _linkage(
            linkage_id="LK-D04-04",
            net_id="NET-D04-PASS",
            from_component="LOUV1",
            to_component="LOUV1",
            mechanism=f"Weighted base plinth under the {pack['reconciled_summary']['estimated_mass_kg']:.0f} kg booth, with 4x 100 kg lockable polyurethane swivel transport casters & washable acoustic arch shell",
            preload_or_clearance="10.0 mm nominal residential 760 mm doorway margin (W=750 mm, honest Tier B tight pass); 72.0 kg CTP-06 static proof load",
            tolerance_ref="TS-D04-06",
            fastener_ref="FJ-D04-01",
            verification_note="CTP-06 static stability proof uses the upgraded 75.0 kg kit ballast cradle (+3.0 kg margin on 72.0 kg target). Caster locking and < 3 deg plinth tilt remain unmeasured on hardware.",
        ),
    ]

    pre_power_safety_gates = [
        {
            "gate_id": "PPG-D04-01",
            "title": "AC Mains Isolation & IP54 Plinth Barrier Verification (Unplugged)",
            "instrument": "True-RMS multimeter (continuity & Megaohm range)",
            "check_procedure": "With GFCI cord unplugged, verify clear polycarbonate barrier over TB1 and measure > 10 MOhm between TB1 AC pins and TB2/TB3/TB4 24 V SELV rails.",
            "pass_criterion": "Open circuit (> 10 MOhm) between 120 V AC mains and all 24 V SELV booth chassis/plinth circuits.",
        },
        _mcu_gate("PPG-D04-02", wiring_harness),
        {
            "gate_id": "PPG-D04-03",
            "title": "Dual-Channel OCC1 and PORT1 Open-on-Trip Check",
            "instrument": (
                "Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, "
                f"and for PORT1 at {_pair_text(wiring_harness, 'PORT1', 'CH1_NC_IN', 'CH1_NC_OUT')} "
                f"and {_pair_text(wiring_harness, 'PORT1', 'CH2_NC_IN', 'CH2_NC_OUT')}"
            ),
            "check_procedure": _occupancy_check("d04", ", obstruct the portal breakbeam (OCC1 too), and trigger the PORT1 E-stop"),
            "pass_criterion": "Each trip opens BOTH channels of its own switch cleanly (> 1 MOhm).",
        },
        {
            "gate_id": "PPG-D04-04",
            "title": "Isolated TB4:3/4 40 C Mechanical TFUSE1 Series Proof",
            "instrument": "Multimeter continuity across TB4:3 (W-D04-17) vs TB4:4 (W-D04-18 -> WASH_V:+24V)",
            "check_procedure": "Lift TFUSE1:OUT spade terminal and verify infinite resistance (OL) between TB4:3 and TB4:4/WASH_V:+24V (zero bridge jumper).",
            "pass_criterion": "Disconnecting TFUSE1 completely isolates WASH_V wall/grate heater and valve supply.",
        },
        {
            "gate_id": "PPG-D04-05",
            "title": "LOUV1 Spring Fail-Open Mechanical Release & Branch Fuse Audit",
            "instrument": "Visual inspection + multimeter ohm check across TB2/TB4 + manual LOUV1 swing test",
            "check_procedure": "Verify F1=6A, F2=15A, F3=4A, F4=0.5A, F5=1A, F6=5A, F7=10A seated, > 100 Ohm across +24 V/0 V, and rooftop LOUV1 damper springs smoothly to 85 deg open unpowered.",
            "pass_criterion": "All 7 branch fuses match schedule, zero short-circuit, and LOUV1 opens freely without binding.",
        },
        _relay_gate("D04", wiring_harness),
    ]

    assembly_stages = [
        {
            "stage_num": 1,
            "stage_id": "STG-D04-01",
            "title": "Weighted Base Plinth, Lockable Casters & Deck Switches",
            "dxf_plates": ["d04_base_plinth_side_plate"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D04-01"), _joint_ref(joints_by_id, "FJ-D04-06")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D04-06")],
            "instructions": [
                "Inspect both 6 mm 6061-T6 base plinth plates (d04_base_plinth_side_plate.dxf) for the Ø35 mm H7 rotary-drum bore, the 310x84 mm rear drawer bay and four pairs of Ø5.5 mm holes.",
                "Bolt plinth plates, sloped washdown basin, and 4x 100 kg lockable transport casters via FJ-D04-01 (16x M6x25 @ 8.5 N*m), confirming overall width <= 750 mm (TS-D04-06, honest Tier B tight pass).",
                _fit_switches("d04", "FJ-D04-06", (0, 1), "inside the plinth plates at those holes"),
            ],
        },
        {
            "stage_num": 2,
            "stage_id": "STG-D04-02",
            "title": "Belt on Its Own Side Plates: 6202-2RS Ø68 mm Drum Rollers, Glide Rails, Passive Mag Brake & 43 Walking Slats",
            "dxf_plates": ["d04_belt_side_plate", "d04_tpe_birch_slat_core"],
            "printable_parts": [],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D04-02"), _joint_ref(joints_by_id, "FJ-D04-03")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D04-02"), _stack_ref(stacks_by_id, "TS-D04-01")],
            "instructions": [
                "Slip-fit 6202-2RS sealed bearings into the unilateral H7 Ø35 mm bores of both belt side plates (d04_belt_side_plate.dxf, 792.0 mm apart; 0.000..+0.036 mm WC fit, TS-D04-02) and secure retainers via FJ-D04-03 @ 9.0 N*m.",
                "Join the two plates with the transverse tie-bars (X=-125, +545, Z=184 mm). Fit the front riser pedestals, twin curved POM-C glide rails (Y=+/-96.65 mm, 193.3 mm span), 8 mm POM-C side tracks and both roller hoods. The front hood's cover slopes down over the trench at the doorway. The tie-bars, pedestals and rails use FJ-D04-02 @ 8.0 N*m.",
                "Mount front/rear Ø68 mm passive aluminum drum rollers with quiet bearing blocks and passive magnetic drag brake caliper (0 W belt drive).",
                "Assemble all 43 marine-sealed birch core slats (d04_tpe_birch_slat_core.dxf + TPE tread) into the endless belt loop on 42.0 mm pitch and verify <= 3.50 mm nominal / <= 3.95 mm WC anti-claw gap (TS-D04-01; LK-D04-03).",
                _seat_piece("belt"),
            ],
        },
        {
            "stage_num": 3,
            "stage_id": "STG-D04-03",
            "title": "Rear Self-Rinsing Grate, Rotary Odor Drum, Wall/Grate Wash Bar & 80 mm Drawer",
            "dxf_plates": ["d04_dock_tray", "d04_booth_relief_grate"],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D04-03"), _stack_ref(stacks_by_id, "TS-D04-05")],
            "instructions": [
                "Mount GATE_M 24 V rotary odor drum and dual torsion return springs at X=-430, Z=152 mm, adjusting the 6 mm EPDM perimeter seal to 2.20 mm compression (TS-D04-03; LK-D04-02).",
                "Seat the 80 mm sealed waste cassette + graywater tank drawer inside the 84 mm plinth bay (Z=34..114 inside Z=32..116, 4.0 mm nominal clearance, TS-D04-05).",
                "Mount the wall/grate wash & warm-breeze bar with thermally bonded 40 C mechanical TFUSE1.",
                _weld_tray("d04"),
                "Lay the 6-slot 304 SS relief grate (d04_booth_relief_grate.dxf) on four dowels in the tray. Together they are the potty dock.",
                _seat_piece("potty dock"),
            ],
        },
        {
            "stage_num": 4,
            "stage_id": "STG-D04-04",
            "title": "Semi-Enclosed Acoustic Arch Shell, Washable Foam Tiles & 760 mm Splash Liners",
            "dxf_plates": ["d04_acoustic_arch_side_frame", "d04_interior_splash_liner"],
            "printable_parts": ["d04_open_portal_breakbeam_hood"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D04-04")],
            "tolerance_checks": [],
            "instructions": [
                "Bolt both 5052-H32 acoustic arch side frames (d04_acoustic_arch_side_frame.dxf) and roof arch onto the plinth via FJ-D04-04 (24x M6x25 + EPDM isolation washers @ 6.5 N*m), confirming 940 mm clear headroom and permanently open front walk-in portal.",
                "Adhere all 8 washable sealed-skin closed-cell acoustic foam tiles inside the upper shell and bolt panoramic side panes + both 440x760 mm interior splash liners (d04_interior_splash_liner.dxf).",
                "Mount twin d04_open_portal_breakbeam_hood housings onto the +X walk-in portal frame to shield OCC1 optical sensors from spray and ambient light.",
            ],
        },
        {
            "stage_num": 5,
            "stage_id": "STG-D04-05",
            "title": "Rooftop Dual-Stage HEPA H13 + 2.5 kg Carbon Turret, Ø204 mm Impeller & Fail-Open LOUV1",
            "dxf_plates": ["d04_rooftop_turret_baffle"],
            "printable_parts": ["d04_80cfm_turret_impeller_204mm", "d04_louver_fail_open_hinge_bracket", "d04_hepa_carbon_filter_latch"],
            "fastener_joints": [_joint_ref(joints_by_id, "FJ-D04-05")],
            "tolerance_checks": [_stack_ref(stacks_by_id, "TS-D04-04")],
            "instructions": [
                "Bolt d04_rooftop_turret_baffle.dxf (Ø224 mm central port) and the turret enclosure onto the booth roof via FJ-D04-05 (12x M5x16 @ 4.8 N*m) with closed-cell acoustic gasket.",
                "Mount the balanced PETG-CF d04_80cfm_turret_impeller_204mm on the 24 V brushless blower shaft verifying 10.00 mm radial tip clearance (9.10..10.90 mm WC, TS-D04-04).",
                "Install H13 HEPA pre-stage + 2.5 kg carbon cassette secured by 4x d04_hepa_carbon_filter_latch clamps, and fit twin d04_louver_fail_open_hinge_bracket clevises with torsion springs proving LOUV1 snaps 10->85 deg open <= 0.40 s unpowered (LK-D04-01; honest Tier B 1.15 kg overhead mass).",
            ],
        },
        {
            "stage_num": 6,
            "stage_id": "STG-D04-06",
            "title": f"IP54 Plinth DIN Rail Enclosure (TB1-TB4), 288 W SELV PSU & {len(wiring_harness)}-Wire Harness",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Mount rear IP54 plinth enclosure above the splash drain line with TB1 (barriered AC), TB2 (24 V SELV/LPS), TB3 (red STO), TB4 (sky-blue DOM-ACT), IEC Class II 24 V 12 A (288 W) PSU, KEST1, KSAFE1, KCMD1 and KCMD2. Mount RST1 where the whole deck is in view, with LED1 beside it.",
                "Wire the eight deck switches in series with the light beam's two outputs: one contact of each switch and one output between TB3:1 and TB3:2, the others between TB3:4 and TB3:5.",
                _set_switches("d04"),
                f"Terminate all {len(wiring_harness)} UL 1015/2464 wires (W-D04-01..{wiring_harness[-1]['wire_id']}) with ferrules and perform 20 N tug tests, keeping every TB3 safety loop isolated from MCU1 (TB2:{_mcu_terminals(wiring_harness)}) and TFUSE1 isolated across TB4:3/4.",
                "Verify zero jumper bridge between TB4:3 (pre-TFUSE1) and TB4:4 (post-TFUSE1 -> WASH_V).",
            ],
        },
        {
            "stage_num": 7,
            "stage_id": "STG-D04-07",
            "title": "Pre-Power Multimeter Gates (PPG-D04-01..06) & Unmanned CTP-01..CTP-06",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "With AC cord unplugged, pass all 6 Pre-Power Safety Gates (PPG-D04-01 through PPG-D04-06) including manual LOUV1 spring fail-open release check.",
                "Energize via GFCI outlet only after qualified owner review; confirm 24.0 V on TB2:1, 0.0 V on TB4 until RST1 is pressed and let go, 0.0 V on TB4 whenever 5.0 kg ballast sits on deck OR portal breakbeam/PORT1 E-stop trips, and LOUV1 snaps to 85 deg open on AC plug pull.",
                PRESS_CORNERS,
                "Review docs/D04_SHOP_CHECKLIST.md and record unmanned CTP-01..CTP-06 measurements using the upgraded 75.0 kg kit ballast cradle (+3.0 kg margin on the 72.0 kg D04 target; hardware_status=unmeasured).",
            ],
        },
    ]

    return {
        "schema": BUILD_MANUAL_SCHEMA,
        "schema_version": 1,
        "machine_id": "d04",
        "code": "D04",
        "display_name": pack["display_name"],
        "cad_revision": pack["cad_revision"],
        "power_architecture": "120 V AC GFCI -> 6 A fuse -> IEC Class II 24 V DC 12 A (288 W) SELV + E-Stop Relay With Manual Reset (KEST1 + RST1) + Dual-Channel OCC1 Hardware STO (KSAFE1) + 40 C Mechanical TFUSE1 + Fail-Open Rooftop LOUV1 (Tier B)",
        "mains_safety_warning": "QUALIFIED REVIEW REQUIRED: Upstream 120 V AC mains wiring to TB1/F1/PSU1 carries lethal shock hazard and must be reviewed and tested by a qualified person before energization. All booth deck and wash circuits operate strictly at <= 24 V DC SELV.",
        "diagram_svg_path": "docs/manuals/d04_harness_diagram.svg",
        "manual_md_path": "docs/D04_BUILD_AND_WIRING_MANUAL.md",
        "shop_checklist_md_path": "docs/D04_SHOP_CHECKLIST.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "source_artifacts": {
            "sub_bom": "machines/d04/sub-bom.json",
            "safety_wiring": "machines/d04/safety-wiring.json",
            "dxf_pack": "machines/d04/dxf-pack.json",
            "bench_pack": "machines/d04/bench-prototype-pack.json",
            "printable_stl_pack": "machines/printable-stl-pack.json",
            "ctp_template": "bench_logs/d04_ctp_template.json",
            "dxf_plate_ids": [p["plate_id"] for p in dxf["plates"]],
            "printable_part_names": printables,
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "safety_net_count": len(safety["nets"]),
        },
        "electrical_wire_count": len(wiring_harness),
        "terminal_blocks": terminal_blocks,
        "wiring_harness": wiring_harness,
        "mechanical_linkages": mechanical_linkages,
        "pre_power_safety_gates": pre_power_safety_gates,
        "assembly_stages": assembly_stages,
        "shop_checklist": _build_shop_checklist_data("d04", intake),
    }


def _build_d06_manual(ctx: dict[str, Any]) -> dict[str, Any]:
    profile = ctx["profiles"]["d06"]
    safety = ctx["safety_all"]["d06"]
    sub_bom = ctx["sub_boms"]["d06"]

    terminal_blocks = [
        {
            "block_id": "TB1",
            "title": "Commercial 240 V AC GFCI Washdown Mains Input Strip (IP65 Barriered, Qualified Electrician Required)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "240 V AC commercial GFCI washdown breaker -> F1 10 A DIN fuse -> isolated dual-rail 48 V / 24 V industrial PSU",
            "color_code": "Gray / Barriered AC Cover",
            "terminals": [
                {"terminal": "TB1:1", "signal": "AC-L1 (via F1 10 A DIN fuse holder)", "connected_wires": ["W-D06-01"]},
                {"terminal": "TB1:2", "signal": "AC-L2/N (return to commercial 240 V GFCI breaker)", "connected_wires": ["W-D06-02"]},
            ],
        },
        {
            "block_id": "TB2",
            "title": "24 V DC Wash/Brake/Odor Bus & 5 V LPS Logic (TB2:1-45) | Isolated 48 V DC Conveyor Bus (TB2:46-49)",
            "domain_id": "DOM-SUPPLY",
            "voltage_rating": "Isolated 48 V DC 10 A (480 W, TB2:46-49 behind DIN barrier) + 24 V DC 20 A (480 W, TB2:1-45) rail (960 W combined) + isolated 5 V LPS buck",
            "color_code": "Amber (+24 V) / Blue (0 V Star-Point) / Slate (5 V LPS) / Amber-Orange (+48 V Barriered)",
            "terminals": [
                {"terminal": "TB2:1", "signal": "+24 V Main Wash/Brake Bus (via F2 15 A DIN fuse)", "connected_wires": ["W-D06-03"]},
                {"terminal": "TB2:2", "signal": "0 V 24 V Star-Point Bus (14 AWG trunk from TB4 24 V 0 V bar)", "connected_wires": ["W-D06-04"]},
                {"terminal": "TB2:3", "signal": "+24 V Continuous 120 CFM Exhaust Blower (via F3 6 A DIN fuse)", "connected_wires": ["W-D06-07"]},
                {"terminal": "TB2:4", "signal": "0 V Exhaust Blower Return", "connected_wires": ["W-D06-08"]},
                {"terminal": "TB2:5", "signal": "+24 V KSAFE1 Relay Coil Supply A1 (via F5 1 A DIN fuse)", "connected_wires": ["W-D06-05"]},
                {"terminal": "TB2:6", "signal": "0 V KSAFE1 Relay Coil Return A2", "connected_wires": ["W-D06-06"]},
                {"terminal": "TB2:7", "signal": "+24 V -> 5 V UL Class 2 / LPS Buck Supply In (via F4 1 A)", "connected_wires": ["W-D06-22"]},
                {"terminal": "TB2:8", "signal": "0 V Isolated 5 V LPS Buck Return", "connected_wires": ["W-D06-23"]},
                {"terminal": "TB2:9", "signal": "Isolated Optocoupled MCU1 -> CONV_M EN Signal Pair (non-safety)", "connected_wires": ["W-D06-24"]},
            ],
        },
        {
            "block_id": "TB3",
            "title": "Safety Loop Strip (KSAFE1: OCC1 + KEST1 + WKEY1 + RST1 #2 | KEST1: PULL1 + RST1 #1 | KWALK1: WKEY1)",
            "domain_id": "DOM-STO",
            "voltage_rating": "24 V DC cross-fault monitored dual-channel NC/NO safety loops (strictly isolated from MCU1 and 48 V rail)",
            "color_code": "Crimson / Safety Red",
            "terminals": [
                {"terminal": "TB3:1", "signal": "STO Ch1 Pulse Out (KSAFE1:S11 -> OCC1:CH1_NC_IN)", "connected_wires": ["W-D06-09"]},
                {"terminal": "TB3:2", "signal": "STO Ch1 Mid-Series (OCC1:CH1_NC_OUT -> KEST1:23)", "connected_wires": ["W-D06-10"]},
                {"terminal": "TB3:3", "signal": "STO Ch1 Monitor Return (WKEY1:CH1_NC_OUT -> KSAFE1:S12)", "connected_wires": ["W-D06-11"]},
                {"terminal": "TB3:4", "signal": "STO Ch2 Pulse Out (KSAFE1:S21 -> OCC1:CH2_NC_IN)", "connected_wires": ["W-D06-12"]},
                {"terminal": "TB3:5", "signal": "STO Ch2 Mid-Series (OCC1:CH2_NC_OUT -> KEST1:33)", "connected_wires": ["W-D06-13"]},
                {"terminal": "TB3:6", "signal": "STO Ch2 Monitor Return (WKEY1:CH2_NC_OUT -> KSAFE1:S22)", "connected_wires": ["W-D06-14"]},
            ],
        },
        {
            "block_id": "TB4",
            "title": "Switched 48 V Conveyor (TB4:1-2), 24 V Macerator, Separate TFUSE1 UV-C/Rinse (TB4:5-6) & 24 V Brake (TB4:8-10)",
            "domain_id": "DOM-ACT",
            "voltage_rating": "48 V DC conveyor (TB4:1-2, isolated 0 V) + 24 V DC wash/macerator/brake (TB4:3-10, 24 V 0 V bar on TB4:4/7/10). All dead when KEST1 opens",
            "color_code": "Sky Blue (+48 V / +24 V Switched) / Crimson (TFUSE1) / Dark Blue (0 V)",
            "terminals": [
                {"terminal": "TB4:1", "signal": "Switched 48 V Conveyor Feed (via F6 10 A DIN fuse)", "connected_wires": ["W-D06-15"]},
                {"terminal": "TB4:2", "signal": "48 V Conveyor 0 V Return (isolated from 24 V 0 V bar -> TB2:47)", "connected_wires": ["W-D06-16"]},
                {"terminal": "TB4:3", "signal": "Switched 24 V Macerator & Flush Feed (via F7 15 A DIN fuse)", "connected_wires": ["W-D06-17"]},
                {"terminal": "TB4:4", "signal": "Macerator 24 V 0 V Return (bridged to TB4 24 V 0 V comb bar)", "connected_wires": ["W-D06-18"]},
                {"terminal": "TB4:5", "signal": "Switched 24 V UV-C/Rinse Feed Upstream of TFUSE1 ONLY (via F8 15 A)", "connected_wires": ["W-D06-19"]},
                {"terminal": "TB4:6", "signal": "Thermal-Gated 24 V UV-C/Rinse Supply Strictly Downstream of TFUSE1:OUT", "connected_wires": ["W-D06-20"]},
                {"terminal": "TB4:7", "signal": "UV-C/Rinse 24 V 0 V Return (bridged to TB4 24 V 0 V comb bar)", "connected_wires": ["W-D06-21"]},
            ],
        },
    ]

    wiring_harness = [
        _wire(
            wire_id="W-D06-01", net_id="NET-D06-PWR",
            from_component="AC_GFCI", from_terminal="L", via_terminal_block="TB1:1",
            to_component="PSU1", to_terminal="AC-L",
            awg=16, circuit_max_current_a=6.0, fuse_id="F1", fuse_rating_a=10.0,
            insulation_color="Black (UL 1015 105 C 600 V)", termination="1.5 mm^2 insulated bootlace ferrule",
            routing_note="240 V AC commercial GFCI feeder inside IP65 barriered mains compartment; >= 10 mm creepage from DC.",
        ),
        _wire(
            wire_id="W-D06-02", net_id="NET-D06-PWR",
            from_component="AC_GFCI", from_terminal="N", via_terminal_block="TB1:2",
            to_component="PSU1", to_terminal="AC-N",
            awg=16, circuit_max_current_a=6.0, fuse_id="F1", fuse_rating_a=10.0,
            insulation_color="Red/White (UL 1015 105 C 600 V)", termination="1.5 mm^2 insulated bootlace ferrule",
            routing_note="Paired 240 V AC return inside strain-relieved IP68 washdown gland; bond chassis PE separately.",
        ),
        _wire(
            wire_id="W-D06-03", net_id="NET-D06-PWR",
            from_component="PSU1", from_terminal="+24V", via_terminal_block="TB2:1",
            to_component="KEST1", to_terminal="43",
            awg=14, circuit_max_current_a=12.0, fuse_id="F2", fuse_rating_a=15.0,
            insulation_color="Brown/Red (+24 V Actuator Bus)", termination="2.5 mm^2 insulated ferrule + DIN bridge bar",
            routing_note="Main 24 V DC feeder into KEST1:43 (separate pole from 48 V KEST1:13). Sized >= 1.25x 12 A max and >= F2 15 A.",
        ),
        _wire(
            wire_id="W-D06-04", net_id="NET-D06-PWR",
            from_component="TB4", from_terminal="0V_24V_COMB_BAR", via_terminal_block="TB2:2",
            to_component="PSU1", to_terminal="0V",
            awg=14, circuit_max_current_a=12.0, fuse_id="F2", fuse_rating_a=15.0,
            insulation_color="Blue (24 V 0 V Star Trunk)", termination="2.5 mm^2 insulated ferrule + DIN bridge bar",
            routing_note="Dedicated 14 AWG 24 V star-point 0 V trunk linking TB4:4/7/10 returns back to PSU1:0V (never bridged to 48 V 0 V).",
        ),
        _wire(
            wire_id="W-D06-05", net_id="NET-D06-PWR",
            from_component="PSU1", from_terminal="+24V_BUS", via_terminal_block="TB2:5",
            to_component="KSAFE1", to_terminal="A1",
            awg=20, circuit_max_current_a=0.2, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/Orange (KSAFE1 Coil +24V)", termination="0.5 mm^2 insulated ferrule",
            routing_note="Dedicated 1 A F5-fused supply feeding industrial force-guided KSAFE1 coil A1 (independent of MCU1).",
        ),
        _wire(
            wire_id="W-D06-06", net_id="NET-D06-PWR",
            from_component="KSAFE1", from_terminal="A2", via_terminal_block="TB2:6",
            to_component="PSU1", to_terminal="0V_BUS",
            awg=20, circuit_max_current_a=0.2, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Blue/Red (KSAFE1 Coil 0V)", termination="0.5 mm^2 insulated ferrule",
            routing_note="Dedicated KSAFE1 coil A2 return to TB2 24 V 0 V star bus.",
        ),
        _wire(
            wire_id="W-D06-07", net_id="NET-D06-FAN",
            from_component="PSU1", from_terminal="+24V_BUS", via_terminal_block="TB2:3",
            to_component="FAN1", to_terminal="+24V",
            awg=18, circuit_max_current_a=4.0, fuse_id="F3", fuse_rating_a=6.0,
            insulation_color="Orange (Continuous 120 CFM Exhaust)", termination="1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2",
            routing_note="Unswitched continuous 96 W rooftop exhaust rail; stays active when KSAFE1 or KEST1 opens.",
        ),
        _wire(
            wire_id="W-D06-08", net_id="NET-D06-FAN",
            from_component="FAN1", from_terminal="0V", via_terminal_block="TB2:4",
            to_component="PSU1", to_terminal="0V_BUS",
            awg=18, circuit_max_current_a=4.0, fuse_id="F3", fuse_rating_a=6.0,
            insulation_color="Blue/White", termination="1.0 mm^2 insulated ferrule + IP67 Deutsch DT-2",
            routing_note="Route along dry rooftop cable conduit clear of washdown spray.",
        ),
        _wire(
            wire_id="W-D06-09", net_id="NET-D06-OCC",
            from_component="KSAFE1", from_terminal="S11", via_terminal_block="TB3:1",
            to_component="OCC1", to_terminal="CH1_NC_IN",
            awg=20, circuit_max_current_a=0.1, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/Yellow (STO Ch1 Pulse)", termination="0.5 mm^2 insulated ferrule + IP67 M12",
            routing_note="KSAFE1 Ch1 test-pulse output feeding series dual-end light curtains + floor weight pads Ch1.",
        ),
        _wire(
            wire_id="W-D06-10", net_id="NET-D06-OCC",
            from_component="OCC1", from_terminal="CH1_NC_OUT", via_terminal_block="TB3:2",
            to_component="KEST1", to_terminal="23",
            awg=20, circuit_max_current_a=0.1, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/Yellow (STO Ch1 Series)", termination="0.5 mm^2 insulated ferrule",
            routing_note="Series Ch1 link from OCC1 into KEST1:23 NO contact, so KSAFE1 opens whenever KEST1 opens.",
        ),
        _wire(
            wire_id="W-D06-11", net_id="NET-D06-WKEY1",
            from_component="WKEY1", from_terminal="CH1_NC_OUT", via_terminal_block="TB3:3",
            to_component="KSAFE1", to_terminal="S12",
            awg=20, circuit_max_current_a=0.1, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/Black (STO Ch1 Return)", termination="0.5 mm^2 insulated ferrule",
            routing_note="Ch1 return to KSAFE1:S12 through WKEY1 NC contact, which opens while the walk key is in.",
        ),
        _wire(
            wire_id="W-D06-12", net_id="NET-D06-OCC",
            from_component="KSAFE1", from_terminal="S21", via_terminal_block="TB3:4",
            to_component="OCC1", to_terminal="CH2_NC_IN",
            awg=20, circuit_max_current_a=0.1, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/Violet (STO Ch2 Pulse)", termination="0.5 mm^2 insulated ferrule + IP67 M12",
            routing_note="Cross-fault monitored Ch2 test-pulse output routed in separate washdown conduit from Ch1.",
        ),
        _wire(
            wire_id="W-D06-13", net_id="NET-D06-OCC",
            from_component="OCC1", from_terminal="CH2_NC_OUT", via_terminal_block="TB3:5",
            to_component="KEST1", to_terminal="33",
            awg=20, circuit_max_current_a=0.1, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/Violet (STO Ch2 Series)", termination="0.5 mm^2 insulated ferrule",
            routing_note="Series Ch2 link from OCC1 into KEST1:33 NO contact.",
        ),
        _wire(
            wire_id="W-D06-14", net_id="NET-D06-WKEY1",
            from_component="WKEY1", from_terminal="CH2_NC_OUT", via_terminal_block="TB3:6",
            to_component="KSAFE1", to_terminal="S22",
            awg=20, circuit_max_current_a=0.1, fuse_id="F5", fuse_rating_a=1.0,
            insulation_color="Red/White (STO Ch2 Return)", termination="0.5 mm^2 insulated ferrule",
            routing_note="Ch2 return to KSAFE1:S22 through WKEY1 NC contact.",
        ),
        _wire(
            wire_id="W-D06-15", net_id="NET-D06-ACT1",
            from_component="KSAFE1", from_terminal="14", via_terminal_block="TB4:1",
            to_component="CONV_M", to_terminal="+48V",
            awg=16, circuit_max_current_a=7.5, fuse_id="F6", fuse_rating_a=10.0,
            insulation_color="Sky Blue (Switched 48 V Conveyor)", termination="1.5 mm^2 insulated ferrule + IP67 washdown plug",
            routing_note="STO-gated 48 V conveyor supply; dead when KSAFE1 drops. Dedicated 24 V SPR_BRK feed sits at TB4:8.",
        ),
        _wire(
            wire_id="W-D06-16", net_id="NET-D06-ACT1",
            from_component="CONV_M", from_terminal="0V_48V", via_terminal_block="TB4:2",
            to_component="TB4", to_terminal="0V_48V_RETURN",
            awg=16, circuit_max_current_a=7.5, fuse_id="F6", fuse_rating_a=10.0,
            insulation_color="Dark Blue/Orange (48 V Conveyor 0 V)", termination="1.5 mm^2 insulated ferrule",
            routing_note="Twisted with W-D06-15; returns strictly to isolated 48 V trunk TB2:47 (never bridged to 24 V 0 V bar).",
        ),
        _wire(
            wire_id="W-D06-17", net_id="NET-D06-ACT2",
            from_component="KSAFE1", from_terminal="24", via_terminal_block="TB4:3",
            to_component="MAC_P", to_terminal="+24V",
            awg=14, circuit_max_current_a=10.0, fuse_id="F7", fuse_rating_a=15.0,
            insulation_color="Cyan (Switched 24 V Macerator)", termination="2.5 mm^2 insulated ferrule + IP67 2-pin",
            routing_note="STO-gated 240 W macerator pump & sanitary flush solenoid supply; 0 V whenever tunnel is occupied.",
        ),
        _wire(
            wire_id="W-D06-18", net_id="NET-D06-ACT2",
            from_component="MAC_P", from_terminal="0V", via_terminal_block="TB4:4",
            to_component="TB4", to_terminal="0V_24V_COMB_BAR",
            awg=14, circuit_max_current_a=10.0, fuse_id="F7", fuse_rating_a=15.0,
            insulation_color="Dark Blue (24 V Actuator 0 V)", termination="2.5 mm^2 insulated ferrule",
            routing_note="Drip-loop before entering dry cable gland; bridged to 24 V 0 V comb bar -> TB2:2.",
        ),
        _wire(
            wire_id="W-D06-19", net_id="NET-D06-THERM",
            from_component="KSAFE1", from_terminal="34", via_terminal_block="TB4:5",
            to_component="TFUSE1", to_terminal="IN",
            awg=14, circuit_max_current_a=10.0, fuse_id="F8", fuse_rating_a=15.0,
            insulation_color="Crimson (UV-C/Rinse Feed Upstream)", termination="2.5 mm^2 high-temp PTFE ferrule + ceramic crimp",
            routing_note="Terminates strictly on TB4:5 (isolated from TB4:6) feeding series 40 C mechanical cutoff TFUSE1:IN.",
        ),
        _wire(
            wire_id="W-D06-20", net_id="NET-D06-ACT3",
            from_component="TFUSE1", from_terminal="OUT", via_terminal_block="TB4:6",
            to_component="UVC_H", to_terminal="+24V_HEATER_HOOD",
            awg=14, circuit_max_current_a=10.0, fuse_id="F8", fuse_rating_a=15.0,
            insulation_color="Crimson/White (Thermal-Gated UV-C/Rinse)", termination="2.5 mm^2 high-temp PTFE ferrule + IP67 2-pin",
            routing_note="Dedicated downstream terminal TB4:6 (zero jumper to TB4:5); TFUSE1 open cuts hot-rinse & UV-C branch <= 40 C.",
        ),
        _wire(
            wire_id="W-D06-21", net_id="NET-D06-ACT3",
            from_component="UVC_H", from_terminal="0V", via_terminal_block="TB4:7",
            to_component="TB4", to_terminal="0V_24V_COMB_BAR",
            awg=14, circuit_max_current_a=10.0, fuse_id="F8", fuse_rating_a=15.0,
            insulation_color="Dark Blue (24 V Actuator 0 V)", termination="2.5 mm^2 high-temp PTFE ferrule",
            routing_note="Route in silicone-sleeved washdown loom; bridged to 24 V 0 V comb bar -> TB2:2.",
        ),
        _wire(
            wire_id="W-D06-22", net_id="NET-D06-CMD",
            from_component="PSU1", from_terminal="+24V_LPS", via_terminal_block="TB2:7",
            to_component="MCU1", to_terminal="5V_BUCK_IN",
            awg=22, circuit_max_current_a=0.5, fuse_id="F4", fuse_rating_a=1.0,
            insulation_color="Violet (LPS Logic Feed)", termination="0.34 mm^2 insulated ferrule",
            routing_note="Feeds isolated 24 V -> 5 V UL Class 2 / LPS buck module powering non-safety MCU1 only.",
        ),
        _wire(
            wire_id="W-D06-23", net_id="NET-D06-CMD",
            from_component="MCU1", from_terminal="5V_BUCK_0V", via_terminal_block="TB2:8",
            to_component="PSU1", to_terminal="0V_BUS",
            awg=22, circuit_max_current_a=0.5, fuse_id="F4", fuse_rating_a=1.0,
            insulation_color="Gray/Blue (LPS 0 V)", termination="0.34 mm^2 insulated ferrule",
            routing_note="Dedicated 0 V return for isolated 5 V LPS buck supply.",
        ),
        _wire(
            wire_id="W-D06-24", net_id="NET-D06-CMD",
            from_component="MCU1", from_terminal="OPTO_TX_PAIR", via_terminal_block="TB2:9",
            to_component="CONV_M", to_terminal="EN",
            awg=22, circuit_max_current_a=0.05, fuse_id="F4", fuse_rating_a=1.0,
            insulation_color="Slate Gray (Shielded Twisted Pair)", termination="0.34 mm^2 insulated ferrule + JST-XH",
            routing_note="Separate non-safety optocoupled enable to CONV_M (dedicated TB2:9); zero connection to KSAFE1 or TB3.",
        ),
    ]

    _add_relay_wires(
        "D06",
        terminal_blocks,
        wiring_harness,
        estop_id="PULL1",
        more_commands=("MAC_P", "UVC_H"),
        reports=("TEMP1", "FAN1", "DIAL1", "LED1"),
        has_walk_key=True,
    )

    tb2_48v_nums = {
        int(w["via_terminal_block"].split(":")[1])
        for w in wiring_harness
        if w["via_terminal_block"].startswith("TB2:") and all(end in D06_48V_ENDS for end in _ends(w))
    }
    tb2_24v_nums = {
        int(w["via_terminal_block"].split(":")[1])
        for w in wiring_harness
        if w["via_terminal_block"].startswith("TB2:")
    } - tb2_48v_nums
    tb4_48v_nums = {
        int(w["via_terminal_block"].split(":")[1])
        for w in wiring_harness
        if w["via_terminal_block"].startswith("TB4:") and all(end in D06_48V_ENDS for end in _ends(w))
    }
    tb4_24v_nums = {
        int(w["via_terminal_block"].split(":")[1])
        for w in wiring_harness
        if w["via_terminal_block"].startswith("TB4:")
    } - tb4_48v_nums
    tb2_24v_rng = f"TB2:{_terminal_ranges(tb2_24v_nums)}"
    tb2_48v_rng = f"TB2:{_terminal_ranges(tb2_48v_nums)}"
    tb4_48v_rng = f"TB4:{_terminal_ranges(tb4_48v_nums)}"
    tb4_24v_rng = f"TB4:{_terminal_ranges(tb4_24v_nums)}"
    tb2_48v_plus = next(w["via_terminal_block"] for w in wiring_harness if (w["from_component"], w["from_terminal"]) == ("PSU1", "+48V"))
    tb2_48v_ret = next(w["via_terminal_block"] for w in wiring_harness if (w["to_component"], w["to_terminal"]) == ("PSU1", "0V_48V"))
    tb2_meta = next(tb for tb in terminal_blocks if tb["block_id"] == "TB2")
    tb2_meta["title"] = f"24 V DC Wash/Brake/Odor Bus & 5 V LPS Logic ({tb2_24v_rng}) | Isolated 48 V DC Conveyor Bus ({tb2_48v_rng})"
    tb2_meta["voltage_rating"] = (
        f"Isolated 48 V DC 10 A (480 W, {tb2_48v_rng} behind DIN barrier) + "
        f"24 V DC 20 A (480 W, {tb2_24v_rng}) rail (960 W combined) + isolated 5 V LPS buck"
    )

    wash_stop_mm = belts.brake_stop_mm(belts.D06_WASH_MPS, belts.D06_BRAKE_MPS2, RELAY_DROP_MS + BRAKE_GRIP_MS)
    walk_stop_mm = belts.brake_stop_mm(belts.D06_WALK_MPS, belts.D06_BRAKE_MPS2, RELAY_DROP_MS + BRAKE_GRIP_MS)
    mechanical_linkages = [
        _linkage(
            linkage_id="LK-D06-01",
            net_id="NET-D06-PASS",
            from_component="UVC_H",
            to_component="UV_SH",
            mechanism="Spring-loaded opaque stainless UV-C shutter mechanically coupled to overhead sanitize hood",
            preload_or_clearance="Fails CLOSED passively whenever KSAFE1 opens or mains fails (120 ms illustrative travel assumption; UV exposure unmeasured)",
            tolerance_ref=None,
            fastener_ref=None,
            verification_note="Verify shutter seats flush with zero light-leak gap on power cut and OCC1 light-curtain trip (CTP-03).",
        ),
        _linkage(
            linkage_id="LK-D06-02",
            net_id="NET-D06-PASS2",
            from_component="CONV_M",
            to_component="SPR_BRK",
            mechanism=f"{belts.D06_BRAKE_NM:g} N*m electromagnetic spring-applied conveyor brake keyed onto drive roller shaft ({belts.D06_BELT_KG:.2f} kg moving belt+rollers, {belts.D06_BRAKE_MPS2:.3f} m/s^2)",
            preload_or_clearance=f"Grips ~{BRAKE_GRIP_MS} ms after 24 V drop (unmeasured assumption); analytical stop ~{wash_stop_mm:.1f} mm from {belts.D06_WASH_MPS:g} m/s wash and ~{walk_stop_mm:.1f} mm from {belts.D06_WALK_MPS:g} m/s walk",
            tolerance_ref=None,
            fastener_ref=None,
            verification_note=f"Verify shaft locks solid at 0 V, stops <= {belts.D06_WASH_STOP_LIMIT_MM:g} mm from {belts.D06_WASH_MPS:g} m/s, and stops <= {belts.D06_WALK_STOP_LIMIT_MM:g} mm on WKEY1 pull (CTP-03).",
        ),
    ]

    pre_power_safety_gates = [
        {
            "gate_id": "PPG-D06-01",
            "title": "240 V AC Mains-to-DC, 48 V-to-24 V & Chassis Isolation Check (Power OFF)",
            "instrument": "Calibrated multimeter / insulation tester (240 V GFCI breaker locked OFF)",
            "check_procedure": f"Measure resistance between TB1:1/TB1:2 (240 V AC) and {tb2_24v_rng} (24 V/logic), {tb2_48v_rng} (48 V), and stainless frame; also check {tb2_48v_rng} (48 V) against {tb2_24v_rng} (24 V/logic) and {tb4_48v_rng} (48 V) against {tb4_24v_rng} (24 V).",
            "pass_criterion": "Open circuit (> 10 MOhm) between 240 V AC and DC/frame, and > 1 MOhm between isolated 48 V and 24 V buses.",
        },
        _mcu_gate("PPG-D06-02", wiring_harness),
        {
            "gate_id": "PPG-D06-03",
            "title": "Dual-Channel OCC1 (Light Curtains + Pads) and PULL1 Cords Open-on-Trip Check",
            "instrument": (
                "Multimeter continuity for OCC1 at TB3:1-2 and TB3:4-5, "
                f"and for PULL1 at {_pair_text(wiring_harness, 'PULL1', 'CH1_NC_IN', 'CH1_NC_OUT')} "
                f"and {_pair_text(wiring_harness, 'PULL1', 'CH2_NC_IN', 'CH2_NC_OUT')}"
            ),
            "check_procedure": "Trigger each floor weight pad (5.0 kg deadweight), interrupt each light curtain, and pull both tunnel-end emergency cords (PULL1) individually.",
            "pass_criterion": "Every single pad, curtain, and pull cord opens BOTH channels of its own safety loop cleanly (> 1 MOhm).",
        },
        {
            "gate_id": "PPG-D06-04",
            "title": "Series 40 C Mechanical TFUSE1 Continuity & Non-Bypass Audit",
            "instrument": "Multimeter continuity + physical trace of TB4:5 (W-D06-19) vs TB4:6 (W-D06-20)",
            "check_procedure": "Unplug TFUSE1 quick-disconnect and check continuity from TB4:5 (KSAFE1:34) to TB4:6 / UVC_H:+24V_HEATER_HOOD.",
            "pass_criterion": "Open circuit (> 1 MOhm) between TB4:5 and TB4:6 when TFUSE1 is lifted; confirms zero bypass of mechanical thermal cutoff.",
        },
        {
            "gate_id": "PPG-D06-05",
            "title": "Dual-Rail Fuse Rating & Polarity Pre-Energization Audit (F1-F11)",
            "instrument": "Visual inspection + multimeter ohm check across TB2 (48 V & 24 V) and TB4",
            "check_procedure": "Verify F1=10A (240V), F2=15A, F3=6A, F4=1A, F5=1A, F6=10A (48V), F7=15A, F8=15A, F9=1A, F10=3A, F11=10A (48V) seated and > 100 Ohm across +48V/0V_48V and +24V/0V rails.",
            "pass_criterion": "All 11 branch fuses match schedule and zero dead-short exists on 48 V or 24 V buses.",
        },
        _relay_gate("D06", wiring_harness),
    ]

    brake_wires = [w["wire_id"] for w in wiring_harness if w["net_id"].startswith("NET-D06-BRAKE")]
    assembly_stages = [
        {
            "stage_num": 1,
            "stage_id": "STG-D06-01",
            "title": "Concrete Floor Anchoring, Welded Stainless Trough & Sanitary P-Trap Drain",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Verify 2100 x 940 mm commercial wet-room clearance (exceeds 760 mm residential doorways -> Tier C commercial only) and dedicated 2-inch sanitary floor drain.",
                "Anchor all 6 bolted floor flanges of stainless_washdown_trough_chassis to commercial concrete using 24x M12x100 stainless expansion anchors.",
                "Couple the 2-inch sanitary P-trap flange, backflow preventer, and plumbed_macerator_sump_cassette below the trough.",
            ],
        },
        {
            "stage_num": 2,
            "stage_id": "STG-D06-02",
            "title": f"Heavy Conveyor Deck, {belts.BELTS['d06'].slats} Perforated POM-C Slats & {belts.D06_BRAKE_NM:g} N*m SPR_BRK Brake",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                f"Install commercial_conveyor_rollers_motor (48 V washdown gearmotor + stainless drum rollers) and mount the {belts.D06_BRAKE_NM:.1f} N*m 24 V spring-applied brake SPR_BRK (LK-D06-02) with its coil varistor.",
                f"Assemble all {belts.BELTS['d06'].slats} heavy_perforated_conveyor_slats ({belts.BELTS['d06'].gap_mm:.1f} mm nominal anti-pinch gap, rated <= 65 kg dogs), commercial_rotary_flush_baffle, and commercial_heavy_relief_grate.",
                "Seat dual IP67 floor weight pads (OCC1) cleanly beneath entry and exit tunnel zones and confirm smooth hand-free conveyor lock at 0 V.",
            ],
        },
        {
            "stage_num": 3,
            "stage_id": "STG-D06-03",
            "title": "Tunnel Gantry Arches, 10 mm Polycarbonate Panels, Light Curtains & Pull Cords",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Bolt the five stainless_tunnel_arch_ribs_canopy gantry arches and seal both 10 mm industrial_tunnel_viewing_panels.",
                "Align both IP67 entry/exit light curtains (OCC1) in series with the floor weight pads so blocking either portal immediately opens both STO channels.",
                "Span emergency pull-cord switches (PULL1) across both tunnel ends and verify positive-opening actuation from either side.",
            ],
        },
        {
            "stage_num": 4,
            "stage_id": "STG-D06-04",
            "title": "Hot-Rinse Rail, Fail-Closed UV-C Shutter Hood & 120 CFM Rooftop Carbon Bank",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "Mount hot_rinse_and_interlocked_uvc_hood with mechanical 40 C manual-reset TFUSE1 thermally bonded to the rinse trim heater and TEMP1 thermistor isolated on its own lead.",
                "Verify fail-closed spring shutter UV_SH (LK-D06-01) snaps opaque cleanly across the UV-C tube with zero power applied.",
                "Bolt commercial_roof_exhaust_bank_shell, rooftop_120cfm_impeller_rotor, and commercial_3p2kg_carbon_bank to the tunnel canopy with downward washdown conduit loops.",
            ],
        },
        {
            "stage_num": 5,
            "stage_id": "STG-D06-05",
            "title": f"IP65 Dual-Rail Panel, TB1-TB4 & Full Harness ({wiring_harness[0]['wire_id']}..{wiring_harness[-1]['wire_id']})",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                f"Mount IP65 stainless electrical enclosure clear of spray jets with touch-safe 240 V AC barrier on TB1 and DIN-partitioned 48 V ({tb2_48v_rng}, {tb4_48v_rng}) and 24 V/logic ({tb2_24v_rng}, {tb4_24v_rng}) sections.",
                "Install isolated 48 V 10 A + 24 V 20 A PSU1, KEST1 (4 NO + 1 NC), KSAFE1 (4 NO + 1 NC), KWALK1 (2 NO + 1 NC), and series force-guided KCMD1/KCMD2 on the DIN rail. Mount RST1, WKEY1, DIAL1 (with a 1.2 kOhm resistor at each end), and LED1 on the operator control panel with full sightline into the tunnel.",
                f"Terminate W-D06-01 through {wiring_harness[-1]['wire_id']} with bootlace ferrules (high-temp PTFE on W-D06-19..21), wiring dedicated 24 V SPR_BRK feeds & isolated return ({', '.join(brake_wires)}) strictly on TB4:8-10 separated from 48 V {tb4_48v_rng}.",
                f"Verify MCU1 lands strictly on TB2:{_mcu_terminals(wiring_harness)} with zero wires to TB3 or 48 V terminals ({tb2_48v_rng}), and only Y32, NC aux, and KCMD1/KCMD2 33-34 NO EDM readbacks reaching MCU1.",
            ],
        },
        {
            "stage_num": 6,
            "stage_id": "STG-D06-06",
            "title": "Pre-Power Multimeter Gates (PPG-D06-01..06) & Unmanned CTP-01..CTP-06 Commissioning",
            "dxf_plates": [],
            "printable_parts": [],
            "fastener_joints": [],
            "tolerance_checks": [],
            "instructions": [
                "With the 240 V AC commercial GFCI breaker locked OFF, pass all 6 Pre-Power Safety Gates (PPG-D06-01 through PPG-D06-06) and log every continuity/isolation reading.",
                f"Energize 240 V AC only under qualified commercial electrician supervision; verify 48.0 V across {tb2_48v_plus} to {tb2_48v_ret} (isolated 48 V return), 24.0 V across TB2:1 to TB2:2 (isolated 24 V return), and 0.0 V across {tb4_48v_rng} (48 V) and TB4:3/5/6/8 to TB4:4 (24 V) until RST1 is pressed and let go once (KEST1) and a second time with the tunnel clear (KSAFE1).",
                "Verify WKEY1 + DIAL1 zero-start, SPR_BRK stop distance on PULL1/WKEY1 trip, UV_SH closure, and paired-status / KCMD EDM LED1 fault latching per docs/D06_SHOP_CHECKLIST.md (zero live dogs).",
            ],
        },
    ]

    return {
        "schema": BUILD_MANUAL_SCHEMA,
        "schema_version": 1,
        "machine_id": "d06",
        "code": "D06",
        "display_name": profile["display_name"],
        "cad_revision": "concept_v1",
        "power_architecture": "240 V AC commercial GFCI -> 10 A fuse -> isolated 48 V DC 10 A (conveyor) + 24 V DC 20 A (wash/brake/exhaust) industrial PSU (960 W) + Dual-NO RST1 Manual Reset (KEST1 + KSAFE1) + KWALK1 + 16 N*m SPR_BRK + 40 C TFUSE1 + Fail-Closed UV_SH",
        "mains_safety_warning": "QUALIFIED COMMERCIAL ELECTRICIAN REQUIRED: Upstream 240 V AC commercial washdown wiring to TB1/F1/PSU1 and 48 V DC conveyor power carry severe shock/energy hazards and must be inspected and tested by a qualified person before energization. UV-C shielding and exposure remain unmeasured.",
        "diagram_svg_path": "docs/manuals/d06_harness_diagram.svg",
        "manual_md_path": "docs/D06_BUILD_AND_WIRING_MANUAL.md",
        "shop_checklist_md_path": "docs/D06_SHOP_CHECKLIST.md",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "source_artifacts": {
            "sub_bom": "machines/d06/sub-bom.json",
            "safety_wiring": "machines/d06/safety-wiring.json",
            "dxf_pack": None,
            "bench_pack": None,
            "printable_stl_pack": None,
            "ctp_template": None,
            "dxf_plate_ids": [],
            "printable_part_names": [],
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "safety_net_count": len(safety["nets"]),
        },
        "electrical_wire_count": len(wiring_harness),
        "terminal_blocks": terminal_blocks,
        "wiring_harness": wiring_harness,
        "mechanical_linkages": mechanical_linkages,
        "pre_power_safety_gates": pre_power_safety_gates,
        "assembly_stages": assembly_stages,
        "shop_checklist": _build_d06_shop_checklist_data(safety),
    }


# The part that carries the E-stop on each powered machine.
ESTOP_SWITCH = {"d01": "PAW1", "d02": "PAW1", "d03": "PAW1", "d04": "PORT1", "d06": "PULL1"}
# Where a loop leaves a contact, keyed by the terminal it enters.
_CONTACT_EXIT = {
    "CH1_NC_IN": "CH1_NC_OUT", "CH2_NC_IN": "CH2_NC_OUT", "CH1_NO_IN": "CH1_NO_OUT", "CH2_NO_IN": "CH2_NO_OUT",
    "NO_IN": "NO_OUT", "23": "24", "33": "34", "11": "12", "21": "22",
}


def _contact_exit(terminal: str) -> str | None:
    part, _, contact = terminal.partition(":")
    return f"{part}:{_CONTACT_EXIT[contact]}" if contact in _CONTACT_EXIT else None


def _ends(wire: dict[str, Any]) -> tuple[str, str]:
    return f"{wire['from_component']}:{wire['from_terminal']}", f"{wire['to_component']}:{wire['to_terminal']}"


def _adjacency(wires: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Precompute O(W) undirected terminal adjacency for loop tracing and feed checks."""
    adj: dict[str, list[str]] = {}
    for a, b in map(_ends, wires):
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    return adj


def _trace_loop(adj: dict[str, list[str]], start: str) -> list[str]:
    """List each contact a relay loop enters, ending where the loop stops, breaks or meets a second wire."""
    path: list[str] = []
    terminal: str | None = start
    while terminal and len(path) < 8:
        joined = adj.get(terminal, [])
        if not joined:
            return [*path, "open"]
        path.append(joined[0])
        if len(joined) > 1 or len(adj.get(joined[0], [])) > 1:
            return [*path, "branch"]
        terminal = _contact_exit(joined[0])
    return path


def _required_loops(machine_id: str) -> dict[str, list[str]]:
    """Every contact each relay loop must pass through, in order, and the terminal it returns to."""
    estop, has_walk_key = ESTOP_SWITCH[machine_id], machine_id in ("d02", "d06")
    last_switch = {"d02": "WKEY1", "d03": "STOW1", "d06": "WKEY1"}.get(machine_id)
    if machine_id == "d06":
        loops = {
            "KSAFE1:Y1": ["KCMD1:11", "KCMD2:11", "KSAFE1:Y2"],
            "KWALK1:Y1": ["KCMD1:21", "KCMD2:21", "KWALK1:Y2"],
            "KEST1:S33": ["RST1:CH1_NO_IN", "KEST1:S34"],
            "KSAFE1:S33": ["RST1:CH2_NO_IN", "KSAFE1:S34"],
        }
    else:
        loops = {"KSAFE1:Y1": ["KCMD1:11", "KCMD2:11", "KSAFE1:Y2"], "KEST1:S33": ["RST1:NO_IN", "KEST1:S34"]}
        if has_walk_key:
            loops["KWALK1:Y1"] = ["KCMD1:21", "KCMD2:21", "KWALK1:Y2"]
    for ch in (1, 2):
        loops[f"KEST1:S{ch}1"] = [f"{estop}:CH{ch}_NC_IN", f"KEST1:S{ch}2"]
        loops[f"KSAFE1:S{ch}1"] = [
            f"OCC1:CH{ch}_NC_IN", f"KEST1:{ch + 1}3",
            *([f"{last_switch}:CH{ch}_NC_IN"] if last_switch else []), f"KSAFE1:S{ch}2",
        ]
        if has_walk_key:
            loops[f"KWALK1:S{ch}1"] = [f"WKEY1:CH{ch}_NO_IN", f"KWALK1:S{ch}2"]
    return loops


def _required_feeds(machine_id: str) -> dict[str, set[str]]:
    """Everything each supply terminal and MCU1 command may feed, from the supply through the relays to the loads."""
    if machine_id == "d06":
        return {
            "PSU1:+48V": {"KEST1:13"},
            "PSU1:+24V": {"KEST1:43"},
            "PSU1:+24V_BUS": {"KEST1:A1", "KSAFE1:A1", "FAN1:+24V"},
            "PSU1:+24V_LPS": {"MCU1:5V_BUCK_IN", "MCU1:TACH_24V", "KEST1:51", "KSAFE1:51", "KWALK1:41", "KCMD1:33", "KCMD2:33"},
            "KEST1:14": {"KSAFE1:13", "KWALK1:13"},
            "KEST1:44": {"KSAFE1:23/33/43", "KWALK1:23", "KWALK1:A1"},
            "KWALK1:14": {"CONV_M:+48V"},
            "KSAFE1:14": {"CONV_M:+48V"},
            # Charge in the 48 V conveyor motor cannot hold the 24 V brake open.
            "KWALK1:24": {"SPR_BRK:+24V"},
            "KSAFE1:44": {"SPR_BRK:+24V"},
            "SPR_BRK:0V": {"CONV_M:BRK_OUT"},
            "KSAFE1:24": {"MAC_P:+24V"},
            "KSAFE1:34": {"TFUSE1:IN"},
            "TFUSE1:OUT": {"UVC_H:+24V_HEATER_HOOD"},
            "MCU1:CMD_ANY": {"KCMD1:A1"},
            "MCU1:CMD_ANY2": {"KCMD2:A1"},
            "MCU1:OPTO_TX_PAIR": {"CONV_M:EN"},
            "MCU1:SPEED_TX": {"CONV_M:SPEED_IN"},
            "MCU1:OPTO_TX2": {"MAC_P:EN"},
            "MCU1:OPTO_TX3": {"UVC_H:EN"},
        }
    if machine_id == "d02":
        return {
            "PSU1:+24V": {"KEST1:13"},
            "PSU1:+24V_BUS": {"KEST1:A1", "KSAFE1:A1", "FAN1:+24V"},
            "PSU1:+24V_LPS": {"MCU1:5V_BUCK_IN", "MCU1:TACH_24V", "KEST1:41", "KSAFE1:51", "KWALK1:41", "KCMD1:33", "KCMD2:33"},
            "KEST1:14": {"KSAFE1:13/23/33/43", "KWALK1:13/23", "KWALK1:A1"},
            "KWALK1:14": {"BELT_M:+24V"},
            "KSAFE1:14": {"BELT_M:+24V"},
            # Charge in the belt motor can keep its feed up after a relay opens, so the brake's stays separate.
            "KWALK1:24": {"SPR_BRK:+24V"},
            "KSAFE1:44": {"SPR_BRK:+24V"},
            "SPR_BRK:0V": {"BELT_M:BRK_OUT"},
            "KSAFE1:24": {"SCRP_M:+24V"},
            "KSAFE1:34": {"TFUSE1:IN"},
            "TFUSE1:OUT": {"WASH_V:+24V_HEATER_SOL"},
            "MCU1:CMD_ANY": {"KCMD1:A1"},
            "MCU1:CMD_ANY2": {"KCMD2:A1"},
            "MCU1:OPTO_TX_PAIR": {"BELT_M:EN"},
            "MCU1:SPEED_TX": {"BELT_M:SPEED_IN"},
            "MCU1:OPTO_TX2": {"SCRP_M:EN"},
            "MCU1:OPTO_TX3": {"WASH_V:EN"},
        }
    rinse = "MIST_V" if machine_id == "d03" else "WASH_V"
    return {
        "PSU1:+24V": {"KEST1:13", "KEST1:A1", "KSAFE1:A1", "FAN1:+24V", "MCU1:5V_BUCK_IN", "KEST1:41", "KSAFE1:41", "KCMD1:33", "KCMD2:33"}
        | {"d01": {"MCU1:TACH_24V"}, "d03": {"STOW1:AUX_NC_IN", "STOW1:AUX_NO_IN"}}.get(machine_id, set()),
        "KEST1:14": {"KSAFE1:13/23"},
        "KSAFE1:14": {"GATE_M:+24V"},
        "KSAFE1:24": {"TFUSE1:IN"},
        "TFUSE1:OUT": {f"{rinse}:+24V"},
        "MCU1:CMD_ANY": {"KCMD1:A1"},
        "MCU1:CMD_ANY2": {"KCMD2:A1"},
        "MCU1:OPTO_TX": {"GATE_M:EN"},
        "MCU1:OPTO_TX2": {f"{rinse}:EN"},
    }


def _status_links(machine_id: str) -> dict[str, set[str]]:
    """Where each status wire must go. They tell MCU1 something, or light a lamp, and power nothing else."""
    kest_nc = "52" if machine_id == "d06" else "42"
    ksafe_nc = "52" if machine_id in ("d02", "d06") else "42"
    links = {
        "TEMP1:SIG": "MCU1:TEMP_IN", "TEMP1:0V": "MCU1:TEMP_0V",
        "KEST1:Y32": "MCU1:KEST_IN", f"KEST1:{kest_nc}": "MCU1:KEST_NC_IN",
        "KSAFE1:Y32": "MCU1:KSAFE_IN", f"KSAFE1:{ksafe_nc}": "MCU1:KSAFE_NC_IN",
        "KCMD1:34": "MCU1:KCMD1_NO_IN", "KCMD2:34": "MCU1:KCMD2_NO_IN",
        "MCU1:LED_OUT": "LED1:+5V", "LED1:0V": "MCU1:LED_0V",
    }
    if machine_id in ("d01", "d02", "d06"):
        links["FAN1:TACH"] = "MCU1:TACH_IN"
    if machine_id == "d02":
        links |= {"DP1:NC_IN": "MCU1:DP_0V", "DP1:NC_OUT": "MCU1:DP_IN"}
    if machine_id in ("d02", "d06"):
        links |= {
            "KWALK1:Y32": "MCU1:KWALK_IN", "KWALK1:42": "MCU1:KWALK_NC_IN",
            "DIAL1:TOP": "MCU1:DIAL_5V", "DIAL1:WIPER": "MCU1:DIAL_IN", "DIAL1:BOTTOM": "MCU1:DIAL_0V",
        }
    if machine_id == "d03":
        links |= {"STOW1:AUX_NC_OUT": "MCU1:STOW_IN", "STOW1:AUX_NO_OUT": "MCU1:STOW_UP_IN"}
    return {end: {far} for end, far in links.items()}


def _check_wiring(machine_id: str, wires: list[dict[str, Any]], src: str) -> None:
    """Account for every wire: loops, feeds, commands, status, 0 V returns, mains, rail isolation & DIN strip boundaries."""
    for w in wires:
        a, b = _ends(w)
        if a == b:
            raise SchemaValidationError(f"{src}.{w['wire_id']}: self-looping wire on {a}")
        if machine_id == "d06":
            in_48 = (a in D06_48V_ENDS, b in D06_48V_ENDS)
            if any(in_48) and not all(in_48):
                raise SchemaValidationError(
                    f"{src}.{w['wire_id']}: D06 wire mixes 48 V conveyor rail with non-48 V endpoint ({a} -> {b})"
                )
    adj = _adjacency(wires)
    loop_terminals: set[str] = set()
    for start, expected in _required_loops(machine_id).items():
        path = _trace_loop(adj, start)
        if path != expected:
            raise SchemaValidationError(f"{src}: loop {start} must run {' -> '.join(expected)} (got {' -> '.join(path)})")
        loop_terminals.update({start, *expected}, filter(None, map(_contact_exit, expected)))
    accounted: set[str] = set(loop_terminals)
    feeds = {**_required_feeds(machine_id), **_status_links(machine_id)}
    fed_by: dict[str, set[str]] = {}
    for source, loads in feeds.items():
        for load in loads:
            fed_by.setdefault(load, set()).add(source)
    for verb, rule in (("be fed by", fed_by), ("feed", feeds)):
        for terminal, allowed in rule.items():
            joined = sorted(adj.get(terminal, []))
            if joined != sorted(allowed):
                raise SchemaValidationError(f"{src}: {terminal} must {verb} {sorted(allowed)} alone (got {joined})")
        accounted.update(rule)
    expected_stat_0v = "PSU1:0V_BUS" if machine_id in ("d02", "d06") else "PSU1:0V"
    expected_tb4_0v = {"d02": "TB4:0V_COMB_BAR", "d06": "TB4:0V_24V_COMB_BAR"}.get(machine_id, "TB4:0V_BAR")
    if adj.get("MCU1:STAT_0V", []) != [expected_stat_0v]:
        raise SchemaValidationError(
            f"{src}: MCU1:STAT_0V must return solely to {expected_stat_0v} (got {adj.get('MCU1:STAT_0V', [])})"
        )
    if "PSU1:0V" not in adj.get(expected_tb4_0v, []):
        raise SchemaValidationError(
            f"{src}: {expected_tb4_0v} must connect back to PSU1:0V (got {adj.get(expected_tb4_0v, [])})"
        )
    if machine_id == "d06":
        if adj.get("CONV_M:BRK_OUT_0V", []) != ["TB4:0V_24V_COMB_BAR"]:
            raise SchemaValidationError(
                f"{src}: CONV_M:BRK_OUT_0V must return solely to TB4:0V_24V_COMB_BAR to close the isolated 24 V SPR_BRK loop (got {adj.get('CONV_M:BRK_OUT_0V', [])})"
            )
        if adj.get("CONV_M:0V_48V", []) != ["TB4:0V_48V_RETURN"]:
            raise SchemaValidationError(
                f"{src}: CONV_M:0V_48V must return solely to TB4:0V_48V_RETURN (got {adj.get('CONV_M:0V_48V', [])})"
            )
        if sorted(adj.get("TB4:0V_48V_RETURN", [])) != ["CONV_M:0V_48V", "PSU1:0V_48V"]:
            raise SchemaValidationError(
                f"{src}: TB4:0V_48V_RETURN must connect CONV_M:0V_48V and PSU1:0V_48V alone (got {sorted(adj.get('TB4:0V_48V_RETURN', []))})"
            )
    # Exact AC mains pairs and explicit 0 V / A2 return topology (forbids AC->SELV bridges or cross-coupled A2/0V returns).
    ac_sep = "-" if machine_id in ("d02", "d06") else "_"
    expected_mains_pairs = {
        frozenset(("AC_GFCI:L", f"PSU1:AC{ac_sep}L")),
        frozenset(("AC_GFCI:N", f"PSU1:AC{ac_sep}N")),
    }
    expected_return_pairs: set[frozenset[str]] = {
        frozenset(("KEST1:A2", expected_stat_0v)),
        frozenset(("KSAFE1:A2", expected_stat_0v)),
        frozenset(("FAN1:0V", expected_stat_0v)),
        frozenset(("MCU1:5V_BUCK_0V", expected_stat_0v)),
        frozenset(("MCU1:STAT_0V", expected_stat_0v)),
        frozenset(("KCMD1:A2", "MCU1:CMD_0V")),
        frozenset(("KCMD2:A2", "MCU1:CMD_0V2")),
        frozenset((expected_tb4_0v, "PSU1:0V")),
    }
    if machine_id in ("d01", "d04"):
        expected_return_pairs |= {frozenset(("GATE_M:0V", expected_tb4_0v)), frozenset(("WASH_V:0V", expected_tb4_0v))}
    elif machine_id == "d03":
        expected_return_pairs |= {frozenset(("GATE_M:0V", expected_tb4_0v)), frozenset(("MIST_V:0V", expected_tb4_0v))}
    elif machine_id == "d02":
        expected_return_pairs |= {
            frozenset(("KWALK1:A2", expected_stat_0v)),
            frozenset(("BELT_M:0V", expected_tb4_0v)),
            frozenset(("SCRP_M:0V", expected_tb4_0v)),
            frozenset(("WASH_V:0V", expected_tb4_0v)),
        }
    elif machine_id == "d06":
        expected_return_pairs |= {
            frozenset(("KWALK1:A2", expected_stat_0v)),
            frozenset(("MAC_P:0V", expected_tb4_0v)),
            frozenset(("UVC_H:0V", expected_tb4_0v)),
            frozenset(("CONV_M:BRK_OUT_0V", expected_tb4_0v)),
            frozenset(("CONV_M:0V_48V", "TB4:0V_48V_RETURN")),
            frozenset(("TB4:0V_48V_RETURN", "PSU1:0V_48V")),
        }
    seen_mains_pairs: set[frozenset[str]] = set()
    seen_return_pairs: set[frozenset[str]] = set()
    switched_load_parts = {
        "BELT_M", "SCRP_M", "WASH_V", "GATE_M", "MIST_V", "CONV_M", "MAC_P", "UVC_H", "SPR_BRK", "TFUSE1",
    }
    for w in wires:
        ends = _ends(w)
        pair = frozenset(ends)
        via_blk = str(w["via_terminal_block"]).partition(":")[0]
        fid = str(w["fuse_id"])
        is_loop = bool(loop_terminals & set(ends))
        is_mains = pair in expected_mains_pairs
        is_return = pair in expected_return_pairs
        if is_mains:
            if pair in seen_mains_pairs:
                raise SchemaValidationError(f"{src}.{w['wire_id']}: duplicate AC mains wire on {ends[0]} <-> {ends[1]}")
            seen_mains_pairs.add(pair)
        if is_return:
            if pair in seen_return_pairs:
                raise SchemaValidationError(f"{src}.{w['wire_id']}: duplicate 0 V / coil return wire on {ends[0]} <-> {ends[1]}")
            seen_return_pairs.add(pair)
        comps = {w["from_component"], w["to_component"]}
        is_switched_load = bool(switched_load_parts & comps) and not ({"MCU1", "PSU1"} & comps)
        if not (accounted & set(ends) or is_return or is_mains):
            raise SchemaValidationError(f"{src}.{w['wire_id']}: nothing calls for a wire from {ends[0]} to {ends[1]}")
        # Strict mains F1 and DIN strip boundaries across all powered machines.
        if (fid == "F1") != is_mains:
            raise SchemaValidationError(
                f"{src}.{w['wire_id']}: fuse F1 must cover AC_GFCI<->PSU1 mains wires exclusively (got {ends[0]}->{ends[1]} on {fid})"
            )
        if (via_blk == "TB1") != is_mains:
            raise SchemaValidationError(
                f"{src}.{w['wire_id']}: TB1 must hold AC mains wires exclusively (got {ends[0]}->{ends[1]} via {w['via_terminal_block']})"
            )
        if (via_blk == "TB3") != is_loop:
            raise SchemaValidationError(
                f"{src}.{w['wire_id']}: TB3 must hold dual-channel safety loops exclusively (got {ends[0]}->{ends[1]} via {w['via_terminal_block']})"
            )
        if "MCU1" in comps and via_blk != "TB2":
            raise SchemaValidationError(
                f"{src}.{w['wire_id']}: MCU1 wires must land strictly on TB2 (got {w['via_terminal_block']})"
            )
        if (via_blk == "TB4") != is_switched_load:
            raise SchemaValidationError(
                f"{src}.{w['wire_id']}: TB4 must hold STO-switched actuator/TFUSE1/SPR_BRK wires exclusively (got {ends[0]}->{ends[1]} via {w['via_terminal_block']})"
            )
        # Strict 48 V / 24 V branch-fuse isolation on D06.
        if machine_id == "d06":
            is_48v = all(end in D06_48V_ENDS for end in ends)
            if (fid in ("F6", "F11")) != is_48v:
                raise SchemaValidationError(
                    f"{src}.{w['wire_id']}: D06 fuses F6/F11 must bind exclusively to 48 V conveyor wires (got {ends[0]}->{ends[1]} on {fid})"
                )
    if seen_mains_pairs != expected_mains_pairs:
        raise SchemaValidationError(
            f"{src}: AC mains wiring missing required pairs {sorted(sorted(p) for p in expected_mains_pairs - seen_mains_pairs)}"
        )
    if seen_return_pairs != expected_return_pairs:
        raise SchemaValidationError(
            f"{src}: 0 V / coil return wiring missing required pairs {sorted(sorted(p) for p in expected_return_pairs - seen_return_pairs)}"
        )

    # A terminal joins every wire on it, so wires may share one only where they already meet at the same part.
    by_block: dict[str, list[dict[str, Any]]] = {}
    for w in wires:
        by_block.setdefault(w["via_terminal_block"], []).append(w)
    for block, sharing in by_block.items():
        if not set.intersection(*(set(_ends(w)) for w in sharing)):
            raise SchemaValidationError(f"{src}: {block} joins separate wires {[w['wire_id'] for w in sharing]}")


def _contact_kind(terminal: str) -> str | None:
    """Whether a relay or switch contact leaves at this terminal, and if so which kind."""
    if terminal in {"14", "24", "34", "44"} or terminal.endswith("NO_OUT"):
        return "no"
    return "nc" if terminal in {"12", "22", "42", "52"} or terminal.endswith("NC_OUT") else None


def _harness_needs(machine_id: str, manual: dict[str, Any], psu_w: float) -> dict[str, dict[str, Any]]:
    """The rating the wire harness asks of each part. Contacts and cutoffs get the 1.25x margin the wires get."""
    wires = manual["wiring_harness"]
    most: dict[str, float] = {}
    for wire in wires:
        for end in _ends(wire):
            most[end] = max(most.get(end, 0.0), float(wire["circuit_max_current_a"]))
    fuses = {str(w["fuse_id"]): float(w["fuse_rating_a"]) for w in wires}
    blocks = {tb["block_id"]: len(tb["terminals"]) for tb in manual["terminal_blocks"]}
    needs: dict[str, dict[str, Any]] = {end.partition(":")[0]: {} for end in most}
    needs.update({fuse: {"fuse_a": fuses} for fuse in fuses}, **{block: {"terminals": blocks} for block in blocks})
    if machine_id == "d06":
        needs["AC_GFCI"] = {"min_a": fuses["F1"], "at": "240 V AC"}
        min_24v_a, min_48v_a = 20.0, 10.0
        if abs(24.0 * min_24v_a + 48.0 * min_48v_a - psu_w) > 1e-6:
            raise SchemaValidationError(
                f"d06: PSU dual-rail power (24 V * {min_24v_a} A + 48 V * {min_48v_a} A) != psu_w ({psu_w} W)"
            )
        needs["PSU1"] = {"min_a": min_24v_a, "min_48v_a": min_48v_a}
    else:
        needs["AC_GFCI"] = {"min_a": fuses["F1"], "at": "120 V AC"}
        needs["PSU1"] = {"min_a": psu_w / 24.0}
    for end in most:
        part, _, terminal = end.partition(":")
        kind = _contact_kind(terminal)
        if kind:
            needs[part][kind] = needs[part].get(kind, 0) + 1
    contact_rails: dict[str, dict[str, str]] = {}
    for source, loads in _required_feeds(machine_id).items():
        part, _, terminal = source.partition(":")
        carried = math.ceil(round(most[source] * 12.5, 6)) / 10  # 1.25x, rounded up to 0.1 A
        rail_v = "48 V DC" if (machine_id == "d06" and source in D06_48V_ENDS) else "24 V DC"
        if part == "TFUSE1":
            needs[part]["min_a"] = carried
        elif terminal == "0V":  # The part this returns to does the switching, so its output carries the current.
            for lpart, _, output in (load.partition(":") for load in loads):
                needs[lpart].setdefault("contacts_a", {})[output] = carried
                contact_rails.setdefault(lpart, {})[output] = rail_v
        elif part not in {"PSU1", "MCU1"}:
            cname = f"{int(terminal) - 1}-{terminal}"
            needs[part].setdefault("contacts_a", {})[cname] = carried
            contact_rails.setdefault(part, {})[cname] = rail_v
        for load in loads:
            lpart, _, lterm = load.partition(":")
            if lterm.startswith(("+24V", "+48V", "5V_BUCK")):
                needs[lpart]["max_a"] = most[load]
                if lterm.startswith("+48V"):
                    needs[lpart]["at"] = "48 V DC"
    for part, rails in contact_rails.items():
        default_at = needs[part].get("at", "24 V DC")
        overrides = {cname: v for cname, v in rails.items() if v != default_at}
        if overrides:
            needs[part]["contacts_at"] = overrides
    if "LED1" in needs:
        needs["LED1"] = {"max_a": most["LED1:+5V"], "at": "5 V DC"}
    if machine_id in deck_switches.PIECES:
        needs["OCC1"]["opens_kg"] = {piece.name: piece.trip_kg for piece in deck_switches.PIECES[machine_id]}
    for source in _status_links(machine_id):
        part, _, terminal = source.partition(":")
        if terminal == "Y32":
            needs[part]["status_a"] = most[source]
    return needs


def _check_parts_rated(needs: dict[str, dict[str, Any]], drawn: set[str], bom: dict[str, Any], src: str) -> None:
    """The parts list must hold every part the harness uses, at the rating the harness needs."""
    listed = {part for row in bom["electrical_parts"] for part in row["ids"]}
    for parts, problem in ((needs.keys() - listed, "leaves out"), (listed - needs.keys() - drawn, "has no use for")):
        if parts:
            raise SchemaValidationError(f"{src}: the parts list {problem} {sorted(parts)}")
    for row in bom["electrical_parts"]:
        # safety_wiring checks these three. They are design limits, not something the wires decide.
        rating = {k: v for k, v in row["rating"].items() if k not in {"start_delay_ms", "trip_c", "grip_ms"}}
        for need in (needs[part] for part in row["ids"] if part in needs):
            if rating != need:
                raise SchemaValidationError(
                    f"{src}: the harness needs {part_label(row['ids'])} rated {need}, but the parts list has {rating}"
                )


def build_machine_manual(
    machine_id: str,
    repo_root: Path | None = None,
    *,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if machine_id not in BUILD_MANUAL_MACHINES:
        raise SchemaValidationError(f"Unsupported build manual machine_id: {machine_id!r}")
    root = repo_root or repo_root_from_module()
    shared = ctx if ctx is not None else _load_shared_context(root)
    if machine_id == "d01":
        manual = _build_d01_manual(shared)
    elif machine_id == "d02":
        manual = _build_d02_manual(shared)
    elif machine_id == "d03":
        manual = _build_d03_manual(shared)
    elif machine_id == "d04":
        manual = _build_d04_manual(shared)
    elif machine_id == "d05":
        manual = _build_d05_manual(shared)
    else:
        manual = _build_d06_manual(shared)
    return validate_build_manual(manual, machine_id, root, ctx=shared)


def validate_build_manual(
    payload: dict[str, Any],
    expected_machine_id: str,
    repo_root: Path | None = None,
    *,
    ctx: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fail-closed validation of build-manual.json safety, ampacity, net & torque parity."""
    if expected_machine_id not in BUILD_MANUAL_MACHINES:
        raise SchemaValidationError(f"Unsupported build manual machine_id: {expected_machine_id!r}")
    root = repo_root or repo_root_from_module()
    shared = ctx if ctx is not None else _load_shared_context(root)
    src = f"machines/{expected_machine_id}/build-manual.json"

    if not isinstance(payload, dict):
        raise SchemaValidationError(f"{src}: payload must be a JSON object")
    if payload.get("schema") != BUILD_MANUAL_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    if require_strict_int(payload.get("schema_version"), f"{src}.schema_version") != 1:
        raise SchemaValidationError(f"{src}: schema_version must be 1")
    if payload.get("machine_id") != expected_machine_id:
        raise SchemaValidationError(f"{src}: machine_id mismatch")
    if payload.get("code") != expected_machine_id.upper():
        raise SchemaValidationError(f"{src}: code mismatch")

    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("bench_measurements") != []:
        raise SchemaValidationError(f"{src}: bench_measurements must remain []")

    safety = shared["safety_all"][expected_machine_id]
    is_commercial = expected_machine_id == "d06"
    pack = None if is_commercial else shared["packs_all"][expected_machine_id]
    intake = None if is_commercial else shared["intake_templates"][expected_machine_id]

    expected_rev = "concept_v1" if is_commercial else pack["cad_revision"]
    if payload.get("cad_revision") != expected_rev:
        raise SchemaValidationError(f"{src}: cad_revision drifted from expected {expected_rev!r}")

    src_arts = payload.get("source_artifacts")
    if not isinstance(src_arts, dict) or set(src_arts.keys()) != EXPECTED_SOURCE_ARTIFACT_KEYS:
        raise SchemaValidationError(
            f"{src}: source_artifacts keys must match {sorted(EXPECTED_SOURCE_ARTIFACT_KEYS)}"
        )
    for res_key in ("dxf_pack", "bench_pack", "printable_stl_pack", "ctp_template"):
        if is_commercial and src_arts[res_key] is not None:
            raise SchemaValidationError(f"{src}: commercial D06 source_artifacts[{res_key!r}] must be None")
        if not is_commercial and not str(src_arts[res_key] or "").strip():
            raise SchemaValidationError(f"{src}: residential source_artifacts[{res_key!r}] must be a non-empty path")

    wire_count = require_strict_int(payload.get("electrical_wire_count"), f"{src}.electrical_wire_count")
    wires = payload.get("wiring_harness")
    tbs = payload.get("terminal_blocks")
    links = payload.get("mechanical_linkages")
    if not isinstance(wires, list) or not isinstance(tbs, list) or not isinstance(links, list):
        raise SchemaValidationError(f"{src}: wiring_harness, terminal_blocks, mechanical_linkages must be lists")
    if wire_count != len(wires):
        raise SchemaValidationError(f"{src}: electrical_wire_count ({wire_count}) != len(wiring_harness) ({len(wires)})")

    safety_nets = {n["net_id"]: n for n in safety["nets"]}
    pack_joints = {} if is_commercial else {j["joint_id"]: j for j in pack["fastener_joints"]}
    pack_stacks = {} if is_commercial else {s["stack_id"]: s for s in pack["tolerance_stackups"]}
    covered_nets: set[str] = set()
    net_endpoints_seen: dict[str, set[str]] = {nid: set() for nid in safety_nets}

    # Validate pre_power_safety_gates non-empty & well-formed (prevents checklist IndexError)
    gates = payload.get("pre_power_safety_gates")
    if not isinstance(gates, list) or len(gates) < 4:
        raise SchemaValidationError(f"{src}: pre_power_safety_gates must contain >= 4 gates")
    seen_gate_ids: set[str] = set()
    for g in gates:
        if not isinstance(g, dict):
            raise SchemaValidationError(f"{src}: gate entry must be an object")
        gid = str(g.get("gate_id", "")).strip()
        if not gid or gid in seen_gate_ids:
            raise SchemaValidationError(f"{src}: missing or duplicate gate_id {gid!r}")
        seen_gate_ids.add(gid)
        for req_k in ("title", "instrument", "check_procedure", "pass_criterion"):
            if not str(g.get(req_k, "")).strip():
                raise SchemaValidationError(f"{src}.{gid}: missing required field {req_k!r}")

    if expected_machine_id == "d05":
        if wire_count != 0 or len(wires) != 0 or len(tbs) != 0:
            raise SchemaValidationError(
                f"{src}: D05 is strictly 0 W zero-electronics (must have 0 electrical wires and 0 terminal blocks)"
            )
    else:
        thermal_load_comp = "UVC_H" if is_commercial else ("MIST_V" if expected_machine_id == "d03" else "WASH_V")
        if wire_count < 1 or len(tbs) != 4:
            raise SchemaValidationError(
                f"{src}: {expected_machine_id.upper()} requires 4 DIN terminal blocks (TB1-TB4) and >= 1 wire"
            )
        tb_wire_map: dict[str, list[str]] = {}
        for tb in tbs:
            if not isinstance(tb, dict) or not isinstance(tb.get("terminals"), list):
                raise SchemaValidationError(f"{src}: malformed terminal_blocks entry")
            for term in tb["terminals"]:
                tname = str(term.get("terminal", "")).strip()
                cw = term.get("connected_wires")
                if not tname or tname in tb_wire_map or not isinstance(cw, list):
                    raise SchemaValidationError(f"{src}: invalid or duplicate terminal {tname!r}")
                tb_wire_map[tname] = [str(x) for x in cw]

        seen_wire_ids: set[str] = set()
        seen_fuses: dict[str, float] = {}
        wire_tb_map: dict[str, list[str]] = {}
        tfuse_in_tbs: set[str] = set()
        tfuse_out_tbs: set[str] = set()
        # KCMD1 and KCMD2 are left out. MCU1 drives their coils, and their contacts sit in loops that touch a relay.
        safety_comp_set = {"KSAFE1", "OCC1", "TFUSE1", "KEST1", "RST1", "KWALK1", "WKEY1", "STOW1", ESTOP_SWITCH[expected_machine_id]}
        safety_tbs: set[str] = set()
        mcu_wires: list[dict[str, Any]] = []
        thermal_load_supply_seen = False

        for w in wires:
            if not isinstance(w, dict):
                raise SchemaValidationError(f"{src}: wire entry must be an object")
            wid = str(w.get("wire_id", ""))
            if not wid or wid in seen_wire_ids:
                raise SchemaValidationError(f"{src}: missing or duplicate wire_id {wid!r}")
            seen_wire_ids.add(wid)

            nid = str(w.get("net_id", ""))
            if nid not in safety_nets:
                raise SchemaValidationError(f"{src}.{wid}: unknown net_id {nid!r} not in safety-wiring.json")
            covered_nets.add(nid)

            fcomp = str(w.get("from_component", ""))
            fterm = str(w.get("from_terminal", ""))
            tcomp = str(w.get("to_component", ""))
            tterm = str(w.get("to_terminal", ""))
            via_tb = str(w.get("via_terminal_block", ""))
            net_endpoints_seen[nid].update((fcomp, tcomp))

            if via_tb not in tb_wire_map:
                raise SchemaValidationError(
                    f"{src}.{wid}: via_terminal_block {via_tb!r} not declared in terminal_blocks"
                )
            wire_tb_map.setdefault(via_tb, []).append(wid)

            for merged_bad in ("S11/S12", "S21/S22", "S22/A1", "S12/A1"):
                if merged_bad in fterm or merged_bad in tterm:
                    raise SchemaValidationError(
                        f"{src}.{wid}: incompatible merged relay terminal {merged_bad!r}"
                    )

            reads_status = tcomp == "MCU1" and (
                fterm in ("Y32", "42", "52") or (fcomp, fterm) in (("STOW1", "AUX_NC_OUT"), ("STOW1", "AUX_NO_OUT"))
            )
            if (fcomp in safety_comp_set or tcomp in safety_comp_set) and not reads_status:
                safety_tbs.add(via_tb)
            if tcomp == "TFUSE1":
                tfuse_in_tbs.add(via_tb)
            if fcomp == "TFUSE1":
                tfuse_out_tbs.add(via_tb)

            # Strict MCU1 direct isolation
            if "MCU1" in (fcomp, tcomp):
                mcu_wires.append(w)
                if (fcomp in safety_comp_set or tcomp in safety_comp_set) and not reads_status or via_tb.startswith("TB3"):
                    raise SchemaValidationError(
                        f"{src}.{wid}: MCU1 wire MUST NOT connect to KSAFE1/STO components or TB3, except to read a status output"
                    )
                for kcmd in ("KCMD1", "KCMD2"):
                    if kcmd in (fcomp, tcomp) and (tterm if tcomp == kcmd else fterm) not in ("A1", "A2", "34"):
                        raise SchemaValidationError(f"{src}.{wid}: MCU1 may reach {kcmd} only at its coil or EDM NO output")

            # Strict bidirectional WASH_V / MIST_V thermal cutoff enforcement
            if thermal_load_comp in (fcomp, tcomp):
                is_zero_v_return = (
                    fcomp == thermal_load_comp
                    and "0V" in fterm
                    and tcomp in ("PSU1", "TB4")
                )
                is_command = fcomp == "MCU1" and fterm.startswith("OPTO_TX") and tterm == "EN"
                if not (is_zero_v_return or is_command):
                    if not (fcomp == "TFUSE1" and tcomp == thermal_load_comp):
                        raise SchemaValidationError(
                            f"{src}.{wid}: {thermal_load_comp} power feed MUST originate strictly downstream of TFUSE1 (got {fcomp}->{tcomp})"
                        )
                    thermal_load_supply_seen = True

            # Strict AWG ampacity & branch-fuse coordination
            awg = require_strict_int(w.get("awg"), f"{src}.{wid}.awg")
            if awg not in AWG_AMPACITY_A:
                raise SchemaValidationError(f"{src}.{wid}: unsupported AWG {awg}")
            amp = require_finite_num(w.get("ampacity_a"), f"{src}.{wid}.ampacity_a")
            if abs(amp - AWG_AMPACITY_A[awg]) > 1e-6:
                raise SchemaValidationError(
                    f"{src}.{wid}: ampacity_a {amp} does not match AWG {awg} rating {AWG_AMPACITY_A[awg]}"
                )
            imax = require_finite_num(w.get("circuit_max_current_a"), f"{src}.{wid}.circuit_max_current_a")
            fuse_id = str(w.get("fuse_id", "")).strip()
            fuse_a = require_finite_num(w.get("fuse_rating_a"), f"{src}.{wid}.fuse_rating_a")
            if not fuse_id or imax <= 0.0 or fuse_a <= 0.0:
                raise SchemaValidationError(f"{src}.{wid}: fuse_id, current, and fuse ratings must be non-empty and > 0")
            if fuse_id in seen_fuses and abs(seen_fuses[fuse_id] - fuse_a) > 1e-6:
                raise SchemaValidationError(
                    f"{src}.{wid}: fuse {fuse_id} rating {fuse_a} A conflicts with earlier {seen_fuses[fuse_id]} A"
                )
            seen_fuses[fuse_id] = fuse_a
            if imax > fuse_a + 1e-6:
                raise SchemaValidationError(
                    f"{src}.{wid}: circuit_max_current_a ({imax} A) exceeds branch fuse ({fuse_a} A)"
                )
            if amp + 1e-6 < 1.25 * imax:
                raise SchemaValidationError(
                    f"{src}.{wid}: AWG {awg} ampacity ({amp} A) < 1.25x load ({1.25 * imax:.2f} A)"
                )
            if amp + 1e-6 < fuse_a:
                raise SchemaValidationError(
                    f"{src}.{wid}: AWG {awg} ampacity ({amp} A) < branch fuse rating ({fuse_a} A)"
                )

        # 1:1 terminal_blocks <-> wiring_harness parity
        for tname, declared_wires in tb_wire_map.items():
            actual_wires = wire_tb_map.get(tname, [])
            if sorted(declared_wires) != sorted(actual_wires):
                raise SchemaValidationError(
                    f"{src}: terminal {tname} connected_wires {declared_wires} != harness wires {actual_wires}"
                )

        # TFUSE1 upstream & downstream wires must never share a terminal block position
        if not tfuse_in_tbs or not tfuse_out_tbs or (tfuse_in_tbs & tfuse_out_tbs):
            raise SchemaValidationError(
                f"{src}: TFUSE1 upstream ({sorted(tfuse_in_tbs)}) and downstream ({sorted(tfuse_out_tbs)}) terminals must be non-empty and disjoint"
            )

        if is_commercial:
            # D06 enforces strict galvanic terminal separation between 48 V and non-48 V wires.
            tb_48v = {str(w["via_terminal_block"]) for w in wires if all(end in D06_48V_ENDS for end in _ends(w))}
            tb_non_48v = {str(w["via_terminal_block"]) for w in wires if not any(end in D06_48V_ENDS for end in _ends(w))}
            if tb_48v & tb_non_48v:
                raise SchemaValidationError(
                    f"{src}: D06 48 V conveyor terminals {sorted(tb_48v & tb_non_48v)} must stay isolated from 24 V / mains terminals"
                )
        _check_wiring(expected_machine_id, wires, src)
        if is_commercial:
            for blk, above in (("TB2", True), ("TB4", False)):
                p48 = sorted(int(t.split(":")[1]) for t in tb_48v if t.startswith(f"{blk}:"))
                p24 = sorted(int(t.split(":")[1]) for t in tb_non_48v if t.startswith(f"{blk}:"))
                contiguous = bool(p48) and p48 == list(range(p48[0], p48[-1] + 1))
                separated = bool(p24) and ((p48[0] > p24[-1]) if above else (p48[-1] < p24[0]))
                if not (contiguous and separated):
                    raise SchemaValidationError(
                        f"{src}: D06 {blk} 48 V terminals {p48} must form a contiguous DIN-barriered bank separate from 24 V/logic {p24}"
                    )
        psu_w = (
            float(MACHINE_POWER_PROFILES_W[expected_machine_id]["psu_rated_w"])
            if is_commercial
            else float(pack["drive_and_safety_screening"]["psu_rated_power_w"])
        )
        needs = _harness_needs(expected_machine_id, payload, psu_w)
        _check_parts_rated(needs, {c["id"] for c in safety["components"]}, shared["sub_boms"][expected_machine_id], src)

        # MCU1 must not share any terminal block position with safety components or mix power + OPTO_TX signal
        mcu_pwr_tbs: set[str] = set()
        mcu_sig_tbs: set[str] = set()
        for mw in mcu_wires:
            mtb = str(mw.get("via_terminal_block", ""))
            if mtb in safety_tbs:
                raise SchemaValidationError(
                    f"{src}.{mw['wire_id']}: MCU1 wire shares terminal {mtb!r} with a safety component"
                )
            if "PSU1" in (mw.get("from_component"), mw.get("to_component")):
                mcu_pwr_tbs.add(mtb)
            else:
                mcu_sig_tbs.add(mtb)
        if not mcu_pwr_tbs or not mcu_sig_tbs or (mcu_pwr_tbs & mcu_sig_tbs):
            raise SchemaValidationError(
                f"{src}: MCU1 5 V LPS power rail ({sorted(mcu_pwr_tbs)}) and OPTO_TX signal ({sorted(mcu_sig_tbs)}) must use separate terminals"
            )

        if not thermal_load_supply_seen:
            raise SchemaValidationError(f"{src}: missing {thermal_load_comp} thermal-protected supply wire")

    seen_link_ids: set[str] = set()
    for lk in links:
        if not isinstance(lk, dict):
            raise SchemaValidationError(f"{src}: mechanical_linkages entry must be an object")
        lid = str(lk.get("linkage_id", ""))
        if not lid or lid in seen_link_ids:
            raise SchemaValidationError(f"{src}: missing or duplicate linkage_id {lid!r}")
        seen_link_ids.add(lid)
        nid = str(lk.get("net_id", ""))
        if nid not in safety_nets:
            raise SchemaValidationError(f"{src}.{lid}: unknown net_id {nid!r} not in safety-wiring.json")
        fcomp = str(lk.get("from_component", "")).strip()
        tcomp = str(lk.get("to_component", "")).strip()
        if not fcomp or not tcomp:
            raise SchemaValidationError(f"{src}.{lid}: mechanical_linkages requires non-empty from/to components")
        if is_commercial:
            if lk.get("tolerance_ref") is not None or lk.get("fastener_ref") is not None:
                raise SchemaValidationError(f"{src}.{lid}: commercial mechanical linkage tolerance_ref/fastener_ref must be None")
        else:
            if str(lk.get("tolerance_ref", "")) not in pack_stacks:
                raise SchemaValidationError(f"{src}.{lid}: unknown tolerance_ref {lk.get('tolerance_ref')!r}")
            if str(lk.get("fastener_ref", "")) not in pack_joints:
                raise SchemaValidationError(f"{src}.{lid}: unknown fastener_ref {lk.get('fastener_ref')!r}")
        net_endpoints_seen[nid].update((fcomp, tcomp))
        covered_nets.add(nid)

    # 1:1 net coverage & endpoint alignment against safety-wiring.json
    missing_nets = sorted(set(safety_nets.keys()) - covered_nets)
    if missing_nets:
        raise SchemaValidationError(
            f"{src}: safety-wiring.json nets uncovered in build manual: {missing_nets}"
        )
    for nid, net in safety_nets.items():
        ep = net_endpoints_seen[nid]
        if net["from_id"] not in ep or net["to_id"] not in ep:
            raise SchemaValidationError(
                f"{src}: net {nid} endpoints ({net['from_id']}->{net['to_id']}) not matched by covering wires/linkages ({sorted(ep)})"
            )

    # Exact fastener torque, tolerance numeric parity & DXF/STL coverage across assembly stages
    seen_joints: set[str] = set()
    seen_stacks: set[str] = set()
    seen_dxfs: set[str] = set()
    seen_stls: set[str] = set()
    stages = payload.get("assembly_stages", [])
    if not isinstance(stages, list) or len(stages) < 6:
        raise SchemaValidationError(f"{src}: assembly_stages must contain >= 6 stages")

    for stg in stages:
        seen_dxfs.update(str(x) for x in stg.get("dxf_plates", []))
        seen_stls.update(str(x) for x in stg.get("printable_parts", []))
        for jr in stg.get("fastener_joints", []):
            jid = str(jr.get("joint_id", ""))
            if jid not in pack_joints:
                raise SchemaValidationError(f"{src}: unknown fastener joint {jid!r}")
            exp_t = float(pack_joints[jid]["recommended_torque_nm"])
            act_t = require_finite_num(jr.get("recommended_torque_nm"), f"{src}.{jid}.torque")
            if abs(act_t - exp_t) > 1e-6:
                raise SchemaValidationError(
                    f"{src}.{jid}: torque {act_t} N*m drifted from bench-prototype-pack.json ({exp_t} N*m)"
                )
            exp_q = int(pack_joints[jid]["qty"])
            act_q = require_strict_int(jr.get("qty"), f"{src}.{jid}.qty")
            if act_q != exp_q:
                raise SchemaValidationError(f"{src}.{jid}: qty {act_q} != {exp_q}")
            seen_joints.add(jid)

        for sr in stg.get("tolerance_checks", []):
            sid = str(sr.get("stack_id", ""))
            if sid not in pack_stacks:
                raise SchemaValidationError(f"{src}: unknown tolerance stack {sid!r}")
            ps = pack_stacks[sid]
            act_nom = require_finite_num(sr.get("nominal_mm"), f"{src}.{sid}.nominal_mm")
            if abs(act_nom - float(ps["nominal_mm"])) > 1e-6:
                raise SchemaValidationError(
                    f"{src}.{sid}: nominal_mm {act_nom} drifted from bench-prototype-pack.json ({ps['nominal_mm']})"
                )
            if sr.get("wc_range_mm") != list(ps["wc_range_mm"]) or sr.get("allowed_range_mm") != list(ps["allowed_range_mm"]):
                raise SchemaValidationError(
                    f"{src}.{sid}: wc_range_mm/allowed_range_mm drifted from bench-prototype-pack.json"
                )
            seen_stacks.add(sid)

    if is_commercial:
        if seen_dxfs or seen_stls:
            raise SchemaValidationError(f"{src}: commercial D06 concept must not declare residential DXF/STL plates")
        if payload.get("shop_checklist") != _build_d06_shop_checklist_data(safety):
            raise SchemaValidationError(f"{src}: D06 shop_checklist drifted from safety-wiring.json")
    else:
        if seen_joints != set(pack_joints.keys()):
            raise SchemaValidationError(
                f"{src}: assembly stages missing fastener joints {sorted(set(pack_joints) - seen_joints)}"
            )
        if seen_stacks != set(pack_stacks.keys()):
            raise SchemaValidationError(
                f"{src}: assembly stages missing tolerance checks {sorted(set(pack_stacks) - seen_stacks)}"
            )
        expected_dxfs = {p["plate_id"] for p in shared["dxf_all"][expected_machine_id]["plates"]}
        expected_stls = {p["part_name"] for p in shared["printables"]["parts"] if p["machine_id"] == expected_machine_id}
        if seen_dxfs != expected_dxfs:
            raise SchemaValidationError(
                f"{src}: assembly stages DXF plate coverage {sorted(seen_dxfs)} != {sorted(expected_dxfs)}"
            )
        if seen_stls != expected_stls:
            raise SchemaValidationError(
                f"{src}: assembly stages printable STL coverage {sorted(seen_stls)} != {sorted(expected_stls)}"
            )

        # Shop checklist parity against the validated intake and kit assignments.
        if payload.get("shop_checklist") != _build_shop_checklist_data(expected_machine_id, intake):
            raise SchemaValidationError(f"{src}: shop_checklist drifted from intake or fixture assignments")

    return payload


def _svg_node_box(
    *,
    node_id: str,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    sub1: str,
    sub2: str,
    fill: str,
    stroke: str,
    dashed: bool = False,
) -> list[str]:
    dash = ' stroke-dasharray="6 4"' if dashed else ""
    cx = x + w / 2.0
    return [
        f'<rect data-role="node-box" data-id="{html.escape(node_id)}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="2.0"{dash}/>',
        f'<text x="{cx:.1f}" y="{y + 22:.1f}" text-anchor="middle" fill="{stroke}" font-family="ui-monospace,monospace" font-size="11" font-weight="700">{html.escape(node_id)}</text>',
        f'<text x="{cx:.1f}" y="{y + 42:.1f}" text-anchor="middle" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="12" font-weight="700">{html.escape(title)}</text>',
        f'<text x="{cx:.1f}" y="{y + 60:.1f}" text-anchor="middle" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="{9.0 if len(sub1) > 40 else 9.5}">{html.escape(sub1)}</text>',
        f'<text x="{cx:.1f}" y="{y + 76:.1f}" text-anchor="middle" fill="#94a3b8" font-family="ui-monospace,monospace" font-size="9">{html.escape(sub2)}</text>',
    ]


def _svg_wire_tag(
    *,
    tag_id: str,
    cx: float,
    cy: float,
    text: str,
    stroke: str,
) -> list[str]:
    w = max(84.0, len(text) * 5.8 + 14.0)
    h = 18.0
    x = cx - w / 2.0
    y = cy - h / 2.0
    return [
        f'<rect data-role="wire-tag" data-id="{html.escape(tag_id)}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="#0b111b" fill-opacity="0.96" stroke="{stroke}" stroke-width="1.1"/>',
        f'<text x="{cx:.1f}" y="{cy + 3.5:.1f}" text-anchor="middle" fill="{stroke}" font-family="ui-monospace,monospace" font-size="9.5" font-weight="700">{html.escape(text)}</text>',
    ]


# Harness drawing. Fill and border of each box, then color, width, dash and arrowhead of each line.
_BOX_STYLES = {
    "supply": ("#1e293b", "#f59e0b"),
    "safety": ("#2c161b", "#ef4444"),
    "reset": ("#2d1f47", "#c084fc"),
    "logic": ("#1e2430", "#94a3b8"),
    "load": ("#132638", "#38bdf8"),
    "passive": ("#132920", "#22c55e"),
}
_LINE_STYLES = {
    "supply": ("#f59e0b", "2.4", "", ' marker-end="url(#arr-amber)"'),
    "safety": ("#ef4444", "2.2", "", ' marker-end="url(#arr-red)"'),
    "loop": ("#ef4444", "2.0", "", ""),
    "reset": ("#c084fc", "2.0", "", ""),
    "load": ("#38bdf8", "2.4", "", ' marker-end="url(#arr-sky)"'),
    "passive": ("#22c55e", "2.2", "", ' marker-end="url(#arr-green)"'),
    "logic": ("#94a3b8", "1.6", ' stroke-dasharray="6 4"', ' marker-end="url(#arr-slate)"'),
    "start": ("#94a3b8", "1.6", ' stroke-dasharray="2 4"', ""),
}
# Zones from left to right. TB3 stands between zones 2 and 3, because every safety loop crosses it.
_ZONE_X, _ZONE_W, _BOX_W, _BOX_H = (16, 300, 684, 968, 1252), 256, 232, 88
_STRIP_X, _STRIP_W = 568, 92
_ROWS = (126, 250, 374, 498, 622)
_ZONES = (
    ("ZONE 1: MAINS (TB1) & 24V SELV (TB2)", "#172033", "#f59e0b"),
    ("ZONE 2: SWITCHES, RESET & LOGIC", "#23151c", "#ef4444"),
    ("ZONE 3: SAFETY RELAYS & KCMD1/2", "#23151c", "#ef4444"),
    ("ZONE 4: SWITCHED 24V (TB4) & TFUSE1", "#122230", "#38bdf8"),
)

# Boxes list: id, zone, row, style, title, then two detail lines.
_HARNESS_DIAGRAMS: dict[str, dict[str, Any]] = {
    "d01": {
        "name": "D01 Rear Potty-Dock Slat-Mill Harness & DIN Strip Map",
        "summary": "120V GFCI -> IEC Class II 24V 10A (240W) SELV | KEST1 E-Stop Relay, Reset by RST1 | Dual-Ch OCC1 STO | Series KCMD1/2 + NO/NC Status | Rev C",
        "accent": "#c4b5fd",
        "load_zone": ("ZONE 5: DRUM, RINSE & SPR_BRK", "#12241d", "#22c55e"),
        "boxes": [
            ("AC_GFCI", 1, 1, "supply", "120 V AC GFCI + TB1 (F1 5A)", "W-D01-01/02 | 16 AWG (16A)", "Rear IP54 AC Mains Input"),
            ("PSU1", 1, 2, "supply", "IEC Class II 24 V 10 A PSU", "240 W SELV (UL 62368-1 ES1)", "Peak Load 183 W (76.3%)"),
            ("TB2", 1, 3, "supply", "DIN Strip TB2 (24 V Supply)", "{supply} Supply | {logic} Logic", "W-D01-03/04 (16 AWG 16A)"),
            ("FAN1", 1, 4, "passive", "45 CFM Rear Carbon Blower", "W-D01-07/08 | 18 AWG (12A)", "22 W | 1.2 kg Bed (0.142 s)"),
            ("PAW1", 2, 1, "safety", "Roller Apron NC + E-Stop", "Ch1 W-D01-33/34 | Ch2 W-D01-35/36", "Dual-Ch, Opens KEST1"),
            ("RST1", 2, 2, "reset", "Press-and-Release Reset", "W-D01-37/38 | 20 AWG", "Acts When the Button Is Let Go"),
            ("OCC1", 2, 4, "safety", "8x Dual-NC Deck Switches", "Ch1 W-D01-09/10 | Ch2 W-D01-12/13", "One Opens at Any Load Over 4 kg"),
            ("MCU1", 2, 5, "logic", "Non-Safety 5 V LPS Cycle MCU", "W-D01-20/21 Buck | W-D01-22/43 Opto", "Reads NO/NC + EDM, Cannot Switch"),
            ("KEST1", 3, 1, "safety", "E-Stop Relay, Manual Start", "W-D01-03 In | W-D01-30 Out", "13/14 Feeds All, Drop <= 25 ms"),
            ("KSAFE1", 3, 3, "safety", "Force-Guided STO Relay", "A1/A2 Coil | S11-S12 & S21-S22", "13/14, 23/24 Drop <= 25 ms"),
            ("KCMD1", 3, 4, "logic", "Command-Off Relay 1 (FG)", "Coil W-D01-23/24 | NC W-D01-27/28", "IEC 61810-3 Series + 33-34 EDM"),
            ("KCMD2", 3, 5, "logic", "Command-Off Relay 2 (FG)", "Coil W-D01-25/26 | NC W-D01-28/29", "IEC 61810-3 Series + 33-34 EDM"),
            ("TB4", 4, 4, "load", "DIN Strip TB4 (Switched 24V)", "TB4:1-2 Gate | TB4:3 IN / TB4:4 OUT", "0 V Comb Bar -> TB2:2 (16AWG)"),
            ("TFUSE1", 4, 5, "safety", "40 C Mechanical Thermal Fuse", "TB4:3 W-D01-17 -> TB4:4 W-D01-18", "Isolated Terminals (No Bridge)"),
            ("GATE_M", 5, 1, "load", "Rotary Odor Drum Motor", "W-D01-15/16 | 18 AWG (12A)", "EN W-D01-22 | 1.8 A (38 W), STO-Gated"),
            ("SPR_BRK", 5, 2, "passive", "Spring Gate + Mag Brake", "LK-D01-01/02 | <= 0.50 s Seal", "Auto-Seals Drum + Deck Drag"),
            ("GLIDE_R", 5, 3, "passive", "Rev C Under-Slat POM Rails", "LK-D01-03/04 | 186.7 mm Span", "0 W Dog-Paced Slat Deck"),
            ("WASH_V", 5, 5, "load", "Under-Dock Rinse & Heater", "W-D01-18/19 | 16 AWG PTFE", "EN W-D01-43 | 155 W, Downstream TB4:4"),
        ],
        "mechanical": [("GATE_M", "SPR_BRK", "LK-D01-01 <=0.50s Seal"), ("SPR_BRK", "GLIDE_R", "LK-D01-03 0W Slat Deck")],
        "gauges": "16 AWG = 16.0 A (F1 5A, F2 12A, F7 10A) | 18 AWG = 12.0 A (F3 3A, F6 5A) | 20 AWG = 7.5 A (F5 1A) | 22 AWG = 5.0 A (F4 0.5A)",
        "warning": "WARNING: 120 V AC GFCI mains work upstream of IEC Class II PSU1 requires qualified human review prior to energization.",
    },
    "d02": {
        "name": "D02 Point-to-Point Wiring Harness & DIN Terminal Strip Map",
        "summary": "120V GFCI -> IEC Class II 24V 12A SELV PSU | KEST1 + KSAFE1 + KWALK1 | Series KCMD1/2 + NO/NC Status | Separate TB4:5/6 TFUSE1 | Rev C",
        "accent": "#94a3b8",
        "load_zone": ("ZONE 5: SWITCHED ACTUATORS & BRAKE", "#12241d", "#22c55e"),
        "zone_labels": {4: "ZONE 4: KWALK1, TB4 & TFUSE1"},
        "boxes": [
            ("AC_GFCI", 1, 1, "supply", "120 V AC GFCI + TB1 (F1 5A)", "W-D02-01/02 | 16 AWG (16A)", "Barriered AC Mains Input"),
            ("PSU1", 1, 2, "supply", "IEC Class II 24 V 12 A PSU", "288 W SELV (UL 62368-1 ES1)", "Peak Load <= 255 W (89%)"),
            ("TB2", 1, 3, "supply", "DIN Strip TB2 (24 V Supply)", "{supply} Supply | {logic} Logic", "W-D02-03/04 (14 AWG 20A)"),
            ("FAN1", 1, 4, "passive", "55 CFM Carbon Sump Blower", "W-D02-07/08 | 18 AWG (12A)", "Continuous 28 W Odor Rail"),
            ("PAW1", 2, 1, "safety", "Roller Apron NC + E-Stop", "Ch1 W-D02-35/36 | Ch2 W-D02-37/38", "Dual-Ch, Opens KEST1"),
            ("RST1", 2, 2, "reset", "Press-and-Release Reset", "W-D02-39/40 | 20 AWG", "Acts When the Button Is Let Go"),
            ("WKEY1", 2, 3, "safety", "Tethered Walk Key", "NC W-D02-41/42 | NO W-D02-46..49", "In: Belt Only | Out: Wash Only"),
            ("OCC1", 2, 4, "safety", "4x Dual-NC Deck Switches", "Ch1 W-D02-09/10 | Ch2 W-D02-12/13", "One Opens at Any Load Over 3.6 kg"),
            ("MCU1", 2, 5, "logic", "Non-Safety 5 V LPS Cycle MCU", "W-D02-22/23 Buck | W-D02-24/59/60 Opto", "Reads NO/NC + EDM, Cannot Switch"),
            ("KEST1", 3, 1, "safety", "E-Stop Relay, Manual Start", "W-D02-03 In | W-D02-32/43/44 Out", "13/14 Feeds All, Drop <= 25 ms"),
            ("KSAFE1", 3, 3, "safety", "Force-Guided STO Relay", "A1/A2 Coil | S11-S12 & S21-S22", "13/14 to 43/44 Drop <= 25 ms"),
            ("KCMD1", 3, 4, "logic", "Command-Off Relay 1 (FG)", "Coil W-D02-25/26 | NC 29/30, 51/52", "IEC 61810-3 Series + 33-34 EDM"),
            ("KCMD2", 3, 5, "logic", "Command-Off Relay 2 (FG)", "Coil W-D02-27/28 | NC 30/31, 52/53", "IEC 61810-3 Series + 33-34 EDM"),
            ("KWALK1", 4, 2, "safety", "Walk-Mode Belt Relay", "W-D02-43/44 In | W-D02-50/62 Out", "Closed Only With the Key In"),
            ("TB4", 4, 4, "load", "DIN Strip TB4 (Switched 24V)", "TB4:1-4 Act | TB4:5 IN / TB4:6 OUT", "TB4:8-9 Brake | 0 V Bar -> TB2:2"),
            ("TFUSE1", 4, 5, "safety", "40 C Mechanical Thermal Fuse", "TB4:5 W-D02-19 -> TB4:6 W-D02-20", "Isolated Terminals (No Bridge)"),
            ("BELT_M", 5, 1, "load", "24 V Soft-Start Belt Motor", "W-D02-15/16/50 | 16 AWG (16A)", "EN W-D02-24/70 | 6.0 A Walk, 2.0 A Wash"),
            ("SPR_BRK", 5, 2, "passive", "8.0 N*m Spring-Applied Brake", "W-D02-61..63 | 20 AWG (7.5A)", f"LK-D02-01 | Grips in {BRAKE_GRIP_MS} ms at 0 V"),
            ("SCRP_M", 5, 4, "load", "Under-Deck Scraper Actuator", "W-D02-17/18 | 18 AWG (12A)", "EN W-D02-59 | 2.5 A, 0 kg Overhead"),
            ("WASH_V", 5, 5, "load", "Warm Rinse Heater + Solenoid", "W-D02-20/21 | 16 AWG PTFE", "EN W-D02-60 | Downstream TB4:6"),
        ],
        "mechanical": [("BELT_M", "SPR_BRK", "LK-D02-01 Fail-Safe")],
        "gauges": "14 AWG = 20.0 A (F2 15A) | 16 AWG = 16.0 A (F1 5A, F6/F8 10A) | 18 AWG = 12.0 A (F3 3A, F7 5A) | 20 AWG = 7.5 A (F5/F9 1A, F10 2A) | 22 AWG = 5.0 A (F4 0.5A)",
        "warning": "WARNING: 120 V AC GFCI mains work upstream of IEC Class II PSU1 requires qualified human review prior to energization.",
    },
    "d03": {
        "name": "D03 Wall-Mount Fold-Away Harness & DIN Terminal Strip Map",
        "summary": "120V GFCI -> IEC Class II 24V 8A (192W) SELV | KEST1 + OCC1 + STOW1 STO | Series KCMD1/2 + NO/NC Status | 16 in Stud Cleats | Rev C",
        "accent": "#6ee7b7",
        "load_zone": ("ZONE 5: ACTUATORS, SPRINGS & CLEATS", "#12241d", "#22c55e"),
        "boxes": [
            ("AC_GFCI", 1, 1, "supply", "120 V AC GFCI + TB1 (F1 5A)", "W-D03-01/02 | 16 AWG (16A)", "Upper Cabinet AC Input"),
            ("PSU1", 1, 2, "supply", "IEC Class II 24 V 8 A PSU", "192 W SELV (UL 62368-1 ES1)", "Peak Load 139 W (72.4%)"),
            ("TB2", 1, 3, "supply", "DIN Strip TB2 (24 V Supply)", "{supply} Supply | {logic} Logic", "W-D03-03/04 (16 AWG 16A)"),
            ("FAN1", 1, 4, "passive", "40 CFM Vertical Carbon Tower", "W-D03-07/08 | 18 AWG (12A)", "19 W | 1.4 kg Bed (0.154 s)"),
            ("PAW1", 2, 1, "safety", "Roller Apron NC + E-Stop", "Ch1 W-D03-33/34 | Ch2 W-D03-35/36", "Dual-Ch, Opens KEST1"),
            ("RST1", 2, 2, "reset", "Press-and-Release Reset", "W-D03-37/38 | 20 AWG", "Acts When the Button Is Let Go"),
            ("STOW1", 2, 3, "safety", "Positive-Opening Fold Switch", "Ch1 W-D03-11/39 | Ch2 W-D03-14/40", "3NC+1NO: Safety + Paired Deck Status"),
            ("OCC1", 2, 4, "safety", "8x Dual-NC Deck Switches", "Ch1 W-D03-09/10 | Ch2 W-D03-12/13", "One Opens at Any Load Over 4 kg"),
            ("MCU1", 2, 5, "logic", "Non-Safety 5 V LPS Cycle MCU", "W-D03-20/21 Buck | W-D03-22/47 Opto", "Reads NO/NC + EDM, Cannot Switch"),
            ("KEST1", 3, 1, "safety", "E-Stop Relay, Manual Start", "W-D03-03 In | W-D03-30 Out", "13/14 Feeds All, Drop <= 25 ms"),
            ("KSAFE1", 3, 3, "safety", "Force-Guided STO Relay", "A1/A2 Coil | S11-S12 & S21-S22", "13/14, 23/24 Drop <= 25 ms"),
            ("KCMD1", 3, 4, "logic", "Command-Off Relay 1 (FG)", "Coil W-D03-23/24 | NC W-D03-27/28", "IEC 61810-3 Series + 33-34 EDM"),
            ("KCMD2", 3, 5, "logic", "Command-Off Relay 2 (FG)", "Coil W-D03-25/26 | NC W-D03-28/29", "IEC 61810-3 Series + 33-34 EDM"),
            ("TB4", 4, 4, "load", "DIN Strip TB4 (Switched 24V)", "TB4:1-2 Gate | TB4:3 IN / TB4:4 OUT", "0 V Comb Bar -> TB2:2 (16AWG)"),
            ("TFUSE1", 4, 5, "safety", "40 C Mechanical Thermal Fuse", "TB4:3 W-D03-17 -> TB4:4 W-D03-18", "Isolated Terminals (No Bridge)"),
            ("GATE_M", 5, 1, "load", "Compact Rotary Drum Motor", "W-D03-15/16 | 18 AWG (12A)", "EN W-D03-22 | 1.5 A (32 W), STO-Gated"),
            ("STRUT1", 5, 2, "passive", "Twin 300 N Pull-Type Springs", "LK-D03-01..03 | Ø12 mm Pivot", "Controls Fold <= 45 deg/s"),
            ("CLEAT1", 5, 3, "passive", "Twin 16 in Stud French Cleats", "LK-D03-04 | 8x M8x75 @ 14 Nm", "{pullout} Pullout SF (No Drywall)"),
            ("MIST_V", 5, 5, "load", "Compact Mist-Rinse & Heater", "W-D03-18/19 | 16 AWG PTFE", "EN W-D03-47 | 115 W, Downstream TB4:4"),
        ],
        "mechanical": [("STRUT1", "CLEAT1", "LK-D03-04 Stud Load Path")],
        "gauges": "16 AWG = 16.0 A (F1 5A, F2 10A, F7 8A) | 18 AWG = 12.0 A (F3 3A, F6 5A) | 20 AWG = 7.5 A (F5 1A) | 22 AWG = 5.0 A (F4 0.5A)",
        "warning": "WARNING: 120 V AC GFCI mains work & 16 in structural wood-stud French cleats require qualified human review prior to loading or energization.",
    },
    "d04": {
        "name": "D04 Enclosed Carbon-Pod Booth Harness & Fail-Open Louver Map",
        "summary": "120V GFCI -> IEC Class II 24V 12A (288W) SELV | KEST1 + OCC1 STO | Series KCMD1/2 + NO/NC Status | Fail-Open LOUV1 (Tier B)",
        "accent": "#f9a8d4",
        "load_zone": ("ZONE 5: ACTUATORS & ACOUSTICS", "#1f1224", "#e879f9"),
        "boxes": [
            ("AC_GFCI", 1, 1, "supply", "120 V AC GFCI + TB1 (F1 6A)", "W-D04-01/02 | 16 AWG (16A)", "IP54 Plinth AC Input"),
            ("PSU1", 1, 2, "supply", "IEC Class II 24 V 12 A PSU", "288 W SELV (UL 62368-1 ES1)", "Peak Load 219 W (76.0%)"),
            ("TB2", 1, 3, "supply", "DIN Strip TB2 (24 V Supply)", "{supply} Supply | {logic} Logic", "W-D04-03/04 (14 AWG 20A)"),
            ("FAN1", 1, 4, "passive", "80 CFM HEPA+Carbon Turret", "W-D04-07/08 | 18 AWG (12A)", "42 W | H13 + 2.5 kg (0.213s)"),
            ("PORT1", 2, 1, "safety", "Open-Portal Guard & E-Stop", "Ch1 W-D04-33/34 | Ch2 W-D04-35/36", "Dual-Ch, Opens KEST1"),
            ("RST1", 2, 2, "reset", "Press-and-Release Reset", "W-D04-37/38 | 20 AWG", "Acts When the Button Is Let Go"),
            ("OCC1", 2, 4, "safety", "8x Deck Switches + Breakbeam", "Ch1 W-D04-09/10 | Ch2 W-D04-12/13", "Opens Over 4 kg or at the Portal"),
            ("MCU1", 2, 5, "logic", "Non-Safety 5 V LPS Cycle MCU", "W-D04-20/21 Buck | W-D04-22/43 Opto", "Reads NO/NC + EDM, Cannot Switch"),
            ("KEST1", 3, 1, "safety", "E-Stop Relay, Manual Start", "W-D04-03 In | W-D04-30 Out", "13/14 Feeds All, Drop <= 25 ms"),
            ("KSAFE1", 3, 3, "safety", "Force-Guided STO Relay", "A1/A2 Coil | S11-S12 & S21-S22", "13/14, 23/24 Drop <= 25 ms"),
            ("KCMD1", 3, 4, "logic", "Command-Off Relay 1 (FG)", "Coil W-D04-23/24 | NC W-D04-27/28", "IEC 61810-3 Series + 33-34 EDM"),
            ("KCMD2", 3, 5, "logic", "Command-Off Relay 2 (FG)", "Coil W-D04-25/26 | NC W-D04-28/29", "IEC 61810-3 Series + 33-34 EDM"),
            ("TB4", 4, 4, "load", "DIN Strip TB4 (Switched 24V)", "TB4:1-2 Gate | TB4:3 IN / TB4:4 OUT", "0 V Comb Bar -> TB2:2 (14AWG)"),
            ("TFUSE1", 4, 5, "safety", "40 C Mechanical Thermal Fuse", "TB4:3 W-D04-17 -> TB4:4 W-D04-18", "Isolated Terminals (No Bridge)"),
            ("GATE_M", 5, 1, "load", "Booth Rotary Odor Drum", "W-D04-15/16 | 18 AWG (12A)", "EN W-D04-22 | 1.8 A (38 W), STO-Gated"),
            ("LOUV1", 5, 2, "passive", "Fail-Open Rooftop Louver", "LK-D04-01 | 10->85 deg <= 0.4s", "Passive Stack Vent (<250 ppm)"),
            ("ACOUST", 5, 3, "passive", "46 dBA Acoustic Shell + Rails", "LK-D04-03/04 | 193.3 mm Span", "1.15 kg Overhead -> Tier B"),
            ("WASH_V", 5, 5, "load", "Wall/Grate Wash & Breeze", "W-D04-18/19 | 16 AWG PTFE", "EN W-D04-43 | 171 W, Downstream TB4:4"),
        ],
        "mechanical": [("GATE_M", "LOUV1", "LK-D04-01 Fail-Open <=0.4s"), ("LOUV1", "ACOUST", "LK-D04-03 43-Slat Deck")],
        "gauges": "14 AWG = 20.0 A (F2 15A) | 16 AWG = 16.0 A (F1 6A, F7 10A) | 18 AWG = 12.0 A (F3 4A, F6 5A) | 20 AWG = 7.5 A (F5 1A) | 22 AWG = 5.0 A (F4 0.5A)",
        "warning": "WARNING: 120 V AC GFCI mains work upstream of IEC Class II PSU1 requires qualified human review; D04 stays Tier B (over 80 kg, 1.15 kg overhead louver).",
    },
    "d06": {
        "name": "D06 Commercial Tunnel Dual-Rail Harness & DIN Strip Map",
        "summary": "240V GFCI -> 48V 10A + 24V 20A PSU (960W) | Dual-NO RST1 (KEST1 + KSAFE1) | KWALK1 + 16 N*m SPR_BRK | Series KCMD1/2 + NO/NC Status | Tier C",
        "accent": "#7dd3fc",
        "load_zone": ("ZONE 5: 48V CONVEYOR, WASH & UV_SH", "#12241d", "#22c55e"),
        "zone_labels": {1: "ZONE 1: 240V AC (TB1) & 48V/24V (TB2)", 4: "ZONE 4: KWALK1, TB4 & TFUSE1"},
        "boxes": [
            ("AC_GFCI", 1, 1, "supply", "240 V AC GFCI + TB1 (F1 10A)", "W-D06-01/02 | 16 AWG (16A)", "IP65 Commercial Mains Input"),
            ("PSU1", 1, 2, "supply", "Dual-Rail 48V 10A + 24V 20A", "960 W Isolated Industrial PSU", "Peak Load 510 W (53.1%) | Wash 486 W"),
            ("TB2", 1, 3, "supply", "DIN Strip TB2 (24V/Logic | 48V)", "24V {supply} | MCU {logic}", "48V TB2:{rail48} (Barrier) | 14/16AWG"),
            ("FAN1", 1, 4, "passive", "120 CFM Rooftop Carbon Bank", "W-D06-07/08 | 18 AWG (12A)", "Continuous 96 W | 3.2 kg Bed"),
            ("PULL1", 2, 1, "safety", "Dual-End E-Stop Pull Cords", "Ch1 W-D06-35/36 | Ch2 W-D06-37/38", "Dual-Ch, Opens KEST1"),
            ("RST1", 2, 2, "reset", "Dual-NO Manual Reset (2 NO)", "KEST1 W-D06-39/40 | KSAFE1 41/42", "1st Press KEST1 | 2nd KSAFE1"),
            ("WKEY1", 2, 3, "safety", "Tethered Walk Key", "NC W-D06-43/44 | NO W-D06-48..51", "In: Belt Only | Out: Wash Only"),
            ("OCC1", 2, 4, "safety", "Dual Curtains + Floor Pads", "Ch1 W-D06-09/10 | Ch2 W-D06-12/13", "IP67 Entry/Exit STO Interlock"),
            ("MCU1", 2, 5, "logic", "Non-Safety 5 V LPS Cycle MCU", "W-D06-22/23 Buck | W-D06-24/61/62 Opto", "Reads NO/NC + EDM, Cannot Switch"),
            ("KEST1", 3, 1, "safety", "E-Stop Relay (4NO + 1NC)", "48V W-D06-86->88/89 | 24V 03->32/45", "Separate 48V/24V Poles, <=25 ms"),
            ("KSAFE1", 3, 3, "safety", "STO Relay (2nd RST1 Reset)", "A1/A2 Coil | S11-S12, S21-S22, S33-34", "4NO+1NC: 48V/24V, Drop <=25 ms"),
            ("KCMD1", 3, 4, "logic", "Command-Off Relay 1 (FG)", "Coil W-D06-25/26 | NC 29/30, 53/54", "IEC 61810-3 Series + 33-34 EDM"),
            ("KCMD2", 3, 5, "logic", "Command-Off Relay 2 (FG)", "Coil W-D06-27/28 | NC 30/31, 54/55", "IEC 61810-3 Series + 33-34 EDM"),
            ("KWALK1", 4, 2, "safety", "Walk-Mode Belt Relay", "48V W-D06-89->52 | 24V 45->64", "Closed Only With the Key In"),
            ("TB4", 4, 4, "load", "DIN Strip TB4 (48V & 24V)", "48V TB4:1-2 | 24V TB4:3-10", "TB4:5/6 TFUSE | TB4:8-10 W-D06-66"),
            ("TFUSE1", 4, 5, "safety", "40 C Mechanical Thermal Fuse", "TB4:5 W-D06-19 -> TB4:6 W-D06-20", "Isolated Terminals (No Bridge)"),
            ("CONV_M", 5, 1, "load", "48 V Washdown Conveyor Drive", "W-D06-15/16/52 | 16 AWG (16A)", "EN W-D06-24/71 | 7.5 A Walk (48V)"),
            ("SPR_BRK", 5, 2, "passive", "16 N*m 24 V Spring Brake", "W-D06-63..65 | 20 AWG (7.5A)", f"LK-D06-02 | ~{BRAKE_GRIP_MS} ms (Assumed)"),
            ("MAC_P", 5, 3, "load", "Plumbed Macerator & Flush", "W-D06-17/18 | 14 AWG (20A)", "EN W-D06-61 | 10 A (240 W), STO"),
            ("UVC_H", 5, 4, "load", "UV-C Hood & Hot-Rinse Rail", "W-D06-20/21 | 14 AWG PTFE", "EN W-D06-62 | 10 A, Downstream TB4:6"),
            ("UV_SH", 5, 5, "passive", "Fail-Closed UV-C Shutter", "LK-D06-01 | 120 ms (Assumed)", "Opaque Mechanical Shield (Unmeasured)"),
        ],
        "mechanical": [("CONV_M", "SPR_BRK", "LK-D06-02 16 N*m Brake"), ("UVC_H", "UV_SH", "LK-D06-01 Fail-Closed")],
        "gauges": "14 AWG = 20.0 A (F2/F7/F8 15A) | 16 AWG = 16.0 A (F1/F6/F11 10A) | 18 AWG = 12.0 A (F3 6A) | 20 AWG = 7.5 A (F5/F9 1A, F10 3A) | 22 AWG = 5.0 A (F4 1A)",
        "warning": "WARNING: 240 V AC commercial GFCI mains & 48 V DC conveyor power require qualified electrician review; UV-C shielding & exposure remain unmeasured (Tier C).",
    },
}


def _terminal_ranges(numbers: set[int]) -> str:
    """Shorten {1, 2, 4, 5, 6} to '1-2 4-6'."""
    runs: list[list[int]] = []
    for n in sorted(numbers):
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return " ".join(str(r[0]) if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in runs)


def _reporters(manual: dict[str, Any]) -> list[str]:
    """The status parts this machine has, in the order they are drawn."""
    joined = {cid for w in manual["wiring_harness"] for cid in (w["from_component"], w["to_component"])}
    return [cid for cid in STATUS_PARTS if cid in joined]


def _harness_bottom(manual: dict[str, Any]) -> int:
    """Where the zones end. A fourth status part needs more room."""
    return _ROWS[-1] + _BOX_H + 30 + 35 * max(0, len(_reporters(manual)) - 3)


def _draw_harness(svg: list[str], manual: dict[str, Any], width: int) -> None:
    """Draw the powered harness. Each line names the two boxes it joins, and TB3 lists its own terminals."""
    mid, code, wires = manual["machine_id"], manual["code"], manual["wiring_harness"]
    diagram, rows = _HARNESS_DIAGRAMS[mid], _ROWS
    bottom = _harness_bottom(manual)
    boxes = {b[0]: (_ZONE_X[b[1] - 1] + 12, rows[b[2] - 1]) for b in diagram["boxes"]}

    def text(x: float, y: float, label: str, size: float, color: str, *, bold: bool = False, mono: bool = True, anchor: str = "start") -> None:
        family = "ui-monospace,monospace" if mono else "ui-sans-serif,system-ui,sans-serif"
        svg.append(
            f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{color}" font-family="{family}" '
            f'font-size="{size}"{" font-weight=\"700\"" if bold else ""}>{html.escape(label)}</text>'
        )

    def wire_between(a: str, b: str, block: str = "TB") -> dict[str, Any]:
        return next(w for w in wires if (w["from_component"], w["to_component"]) == (a, b) and w["via_terminal_block"].startswith(block))

    def link(a: str, b: str, style: str, points: list[tuple[float, float]], *, role: str = "wire-route") -> None:
        color, stroke, dash, arrow = _LINE_STYLES[style]
        path = " L ".join(f"{x:g} {y:g}" for x, y in points)
        svg.append(f'<path data-role="{role}" data-from="{a}" data-to="{b}" d="M {path}" fill="none" stroke="{color}" stroke-width="{stroke}"{dash}{arrow}/>')

    def down(a: str, b: str, style: str, *, role: str = "wire-route") -> None:
        """Straight down from one box to the next."""
        x = boxes[a][0] + _BOX_W / 2
        link(a, b, style, [(x, boxes[a][1] + _BOX_H), (x, boxes[b][1])], role=role)

    def across(a: str, b: str, style: str, dy_a: float, dy_b: float, *, turn: float | None = None) -> None:
        """Right edge of one box to the left edge of another, with an optional step between them."""
        (ax, ay), (bx, by) = boxes[a], boxes[b]
        middle = [] if turn is None else [(turn, ay + dy_a), (turn, by + dy_b)]
        link(a, b, style, [(ax + _BOX_W, ay + dy_a), *middle, (bx, by + dy_b)])

    text(32, 40, f"{diagram['name']} ({wires[0]['wire_id']}..{wires[-1]['wire_id'][-2:]} | TB1-TB4)", 18, "#f8fafc", bold=True, mono=False)
    text(32, 62, diagram["summary"], 11, diagram["accent"])
    renamed = diagram.get("zone_labels", {})
    for zone, (x, (label, fill, color)) in enumerate(zip(_ZONE_X, (*_ZONES, diagram["load_zone"])), start=1):
        label = renamed.get(zone, label)
        svg.append(f'<rect x="{x}" y="92" width="{_ZONE_W}" height="{bottom - 92}" rx="10" fill="{fill}" stroke="{color}" stroke-opacity="0.55" stroke-width="1.4"/>')
        text(x + 12, 114, label, 10.5, color, bold=True)

    # Power path, from mains to every load.
    motor = "CONV_M" if mid == "d06" else ("BELT_M" if mid == "d02" else "GATE_M")
    rinse = "UVC_H" if mid == "d06" else ("MIST_V" if mid == "d03" else "WASH_V")
    down("AC_GFCI", "PSU1", "supply")
    down("PSU1", "TB2", "supply")
    down("TB2", "FAN1", "passive")
    (tx, ty), (rx, ry) = boxes["TB2"], boxes["KEST1"]
    link("TB2", "KEST1", "supply", [(tx + _BOX_W, ty + 22), (286, ty + 22), (286, 85), (672, 85), (672, ry + 22), (rx, ry + 22)])
    down("KEST1", "KSAFE1", "supply")
    if "KWALK1" in boxes:
        across("KEST1", "KWALK1", "supply", 44, 22, turn=954)
        down("KWALK1", "TB4", "load")
        if mid == "d06":
            across("TB4", "MAC_P", "load", 58, 58, turn=1226)
        else:
            across("TB4", "SCRP_M", "load", 58, 58)
    across("KSAFE1", "TB4", "load", 44, 44, turn=954)
    across("TB4", motor, "load", 22, 44, turn=1238)
    down("TB4", "TFUSE1", "safety")
    if mid == "d06":
        across("TFUSE1", rinse, "safety", 44, 58, turn=1238)
    else:
        across("TFUSE1", rinse, "safety", 44, 44)
    if "KWALK1" in boxes:
        # The brake has its own feed. Its 0 V side returns through the belt drive, so that line points up.
        across("TB4", "SPR_BRK", "load", 40, 44, turn=1250)
        brake_x = boxes[motor][0] + 204
        link("SPR_BRK", motor, "logic", [(brake_x, boxes["SPR_BRK"][1]), (brake_x, boxes[motor][1] + _BOX_H)])
    for a, b, _label in diagram["mechanical"]:
        down(a, b, "passive", role="mechanical-link")

    # MCU1 reaches only the KCMD1/KCMD2 coils and the inputs of each load, all clear of TB3.
    across("MCU1", "KCMD1", "logic", 68, 76, turn=684)
    across("MCU1", "KCMD2", "logic", 78, 78)
    commands = [w for w in wires if w["from_component"] == "MCU1" and w["from_terminal"].startswith(("OPTO_TX", "SPEED_TX"))]
    mx, my = boxes["MCU1"]
    for load in dict.fromkeys(w["to_component"] for w in commands):
        lx, ly = boxes[load]
        link("MCU1", load, "logic", [(mx + 116, my + _BOX_H), (mx + 116, bottom - 14), (width - 14, bottom - 14), (width - 14, ly + 44), (lx + _BOX_W, ly + 44)])

    # The paired status outputs (Y32 + NC aux) and KCMD1/KCMD2 NO EDM outputs share one path down to MCU1, below TB3.
    relay_status = [w for w in wires if w["to_component"] == "MCU1" and w["from_terminal"] in ("Y32", "42", "52", "34")]
    for comp in dict.fromkeys(w["from_component"] for w in relay_status):
        rx, ry = boxes[comp]
        if comp == "KCMD1":
            link(comp, "MCU1", "logic", [(rx, ry + 44), (672, ry + 44), (672, my + 50), (mx + _BOX_W, my + 50)])
        elif comp == "KCMD2":
            link(comp, "MCU1", "logic", [(rx, my + 50), (mx + _BOX_W, my + 50)])
        else:
            link(comp, "MCU1", "logic", [(rx, ry + 78), (672, ry + 78), (672, my + 50), (mx + _BOX_W, my + 50)])

    # What reports to MCU1 sits to its left, in half-height boxes under FAN1.
    reporters = _reporters(manual)
    tall, pitch, title_y, wires_y = (40, 48, 17, 32) if len(reporters) < 3 else (30, 35, 13, 24)
    for n, cid in enumerate(reporters):
        x, y = _ZONE_X[0] + 12, rows[4] + pitch * n
        own = [w for w in wires if cid in (w["from_component"], w["to_component"])]
        fill, stroke = _BOX_STYLES["logic"]
        svg.append(f'<rect data-role="node-box" data-id="{cid}" x="{x}" y="{y}" width="{_BOX_W}" height="{tall}" rx="8" fill="{fill}" stroke="{stroke}" stroke-width="2.0" stroke-dasharray="6 4"/>')
        text(x + _BOX_W / 2, y + title_y, f"{cid} {STATUS_PARTS[cid][0]}", 11, "#f8fafc", bold=True, anchor="middle")
        text(x + _BOX_W / 2, y + wires_y, f"{own[0]['wire_id']}{'/' if len(own) == 2 else '..'}{own[-1]['wire_id'][-2:]} | {own[0]['awg']} AWG", 9.5, "#cbd5e1", anchor="middle")
        middle = y + tall / 2
        ends = [(x + _BOX_W, middle), (mx, middle)]
        if middle > my + _BOX_H:  # Below MCU1, so the line meets its lower edge
            ends[1:] = [(mx + 24, middle), (mx + 24, my + _BOX_H)]
        if own[0]["from_component"] == "MCU1":
            link("MCU1", cid, "logic", ends[::-1])
        else:
            link(cid, "MCU1", "logic", ends)
    speed = [w for w in wires if "TACH" in w["to_terminal"]]
    if speed:
        fx, fy = boxes["FAN1"]
        link("FAN1", "MCU1", "logic", [(fx + _BOX_W, fy + 66), (286, fy + 66), (286, my + 4), (mx, my + 4)])
    if mid == "d03":
        sx, sy = boxes["STOW1"]
        link("STOW1", "MCU1", "logic", [(sx, sy + 66), (286, sy + 66), (286, my + 4), (mx, my + 4)])

    # Every safety loop lands on TB3. The numbers are the terminals each part uses, taken from the wire list.
    strip_right = _STRIP_X + _STRIP_W
    labels: list[tuple[float, float, str, str, str]] = []
    for cid, zone, _row, style, *_rest in diagram["boxes"]:
        used = {int(w["via_terminal_block"][4:]) for w in wires if cid in (w["from_component"], w["to_component"]) and w["via_terminal_block"].startswith("TB3:")}
        if not used:
            continue
        x, y = boxes[cid]
        line = "reset" if style == "reset" else "start" if style == "logic" else "loop"
        color = _LINE_STYLES[line][0]
        if zone == 2:
            y += 30
            link(cid, "TB3", line, [(x + _BOX_W, y), (_STRIP_X, y)])
            labels.append((_STRIP_X + 6, y + 3, _terminal_ranges(used), color, "start"))
        else:
            y += 18 if cid == "KCMD2" else 62
            link(cid, "TB3", line, [(x, y), (strip_right, y)])
            labels.append((strip_right - 6, y + 3, _terminal_ranges(used), color, "end"))
    kx, ky = boxes["KSAFE1"]
    pulse_y = ky + _BOX_H + (rows[1] - rows[0] - _BOX_H) / 2
    link("KSAFE1", "TB3", "safety", [(kx + 160, ky + _BOX_H), (kx + 160, pulse_y), (strip_right, pulse_y)])

    for bid, _zone, _row, style, title, sub1, sub2 in diagram["boxes"]:
        if "{pullout}" in sub2:  # the margin that the manual works out for D03's wall bolts
            cleats = next(lk for lk in manual["mechanical_linkages"] if lk["linkage_id"] == "LK-D03-04")
            sub2 = sub2.format(pullout=cleats["preload_or_clearance"].rpartition("(")[2].partition(" ")[0])
        if bid == "TB2":
            tb2_wires = [w for w in wires if w["via_terminal_block"].startswith("TB2:")]
            rail48 = {int(w["via_terminal_block"][4:]) for w in tb2_wires if mid == "d06" and all(end in D06_48V_ENDS for end in _ends(w))}
            logic_t = {int(w["via_terminal_block"][4:]) for w in tb2_wires if "MCU1" in (w["from_component"], w["to_component"])}
            supply_t = {int(w["via_terminal_block"][4:]) for w in tb2_wires} - logic_t - rail48
            fmt_args = {
                "supply": _terminal_ranges(supply_t).replace(" ", ", "),
                "logic": _terminal_ranges(logic_t).replace(" ", ", "),
                "rail48": _terminal_ranges(rail48).replace(" ", ", "),
            }
            sub1 = sub1.format(**fmt_args)
            sub2 = sub2.format(**fmt_args)
        fill, stroke = _BOX_STYLES[style]
        x, y = boxes[bid]
        svg.extend(_svg_node_box(node_id=bid, x=x, y=y, w=_BOX_W, h=_BOX_H, title=title, sub1=sub1, sub2=sub2, fill=fill, stroke=stroke, dashed=style == "logic"))
    strip_bottom = rows[-1] + 28
    svg.append(f'<rect data-role="node-box" data-id="TB3" x="{_STRIP_X}" y="{rows[0]}" width="{_STRIP_W}" height="{strip_bottom - rows[0]}" rx="6" fill="#2c161b" stroke="#ef4444" stroke-width="2.0"/>')
    text(_STRIP_X + _STRIP_W / 2, rows[0] + 16, "TB3", 11, "#ef4444", bold=True, anchor="middle")
    for lx, ly, label, color, anchor in labels:
        if len(label) > 13 and " " in label:
            parts = label.split(" ")
            mid_idx = max(1, len(parts) // 2)
            text(lx, ly - 5, " ".join(parts[:mid_idx]), 9.0, color, bold=True, anchor=anchor)
            text(lx, ly + 6, " ".join(parts[mid_idx:]), 9.0, color, bold=True, anchor=anchor)
        else:
            text(lx, ly, label, 9.5, color, bold=True, anchor=anchor)

    thermal = wire_between("KSAFE1", "TFUSE1")
    psu_kest = [
        w for w in wires
        if (w["from_component"], w["to_component"]) == ("PSU1", "KEST1")
        and w["from_terminal"] in ("+24V", "+48V")
        and w["to_terminal"] in ("13", "43")
    ]
    kest_ksafe = [w for w in wires if (w["from_component"], w["to_component"]) == ("KEST1", "KSAFE1") and w["via_terminal_block"].startswith("TB2")]
    trunk, feed = psu_kest[0], kest_ksafe[0]
    if len(psu_kest) > 1:
        ret48 = next(w for w in wires if (w["from_component"], w["to_component"]) == ("TB4", "PSU1") and w["to_terminal"] == "0V_48V")
        w03_text = f"24V W-{code}-03/04 | 48V {psu_kest[1]['wire_id']}/{ret48['wire_id'][-2:]}"
    else:
        w03_text = f"W-{code}-03/04 ({trunk['awg']}AWG)"
    if len(kest_ksafe) > 1:
        feed_ids = "/".join(w["wire_id"] if i == 0 else w["wire_id"][-2:] for i, w in enumerate(kest_ksafe))
        feed_text = f"{feed_ids} 24V/48V After KEST1"
    else:
        feed_text = f"{feed['wire_id']} Feed After KEST1"
    command_ids, tb4_x = "/".join(w["wire_id"][-2:] for w in commands), boxes["TB4"][0] + _BOX_W / 2
    supply_x, relay_x, gap = boxes["PSU1"][0] + _BOX_W / 2, boxes["KSAFE1"][0] + _BOX_W / 2, (rows[1] - rows[0] - _BOX_H) / 2
    tags = [
        ("TAG-W01", supply_x, rows[1] - gap, f"W-{code}-01/02 (16AWG)", "#f59e0b"),
        ("TAG-W03", supply_x, rows[2] - gap, w03_text, "#f59e0b"),
        ("TAG-W07", supply_x, boxes["FAN1"][1] - gap, f"W-{code}-07/08 (18AWG)", "#22c55e"),
        ("TAG-TB23", kx + 72, pulse_y, f"W-{code}-09/12 KSAFE1->TB3", "#ef4444"),
        ("TAG-THERM", tb4_x, boxes["TFUSE1"][1] - gap, f"{thermal['via_terminal_block']} {thermal['wire_id']} ({thermal['awg']}AWG)", "#ef4444"),
        ("TAG-OPTO", relay_x, bottom - 14, f"W-{code}-{command_ids} ({commands[0]['awg']}AWG Opto Non-Safety)", "#94a3b8"),
        ("TAG-FEED", relay_x, boxes["KEST1"][1] + _BOX_H + 50, feed_text, "#f59e0b"),
    ]
    if "KWALK1" in boxes:
        walk = wire_between("KWALK1", motor)
        brake = wire_between("KWALK1", "SPR_BRK")
        tags.append(("TAG-WALK", tb4_x, rows[2] + 44, f"{walk['wire_id']}/{brake['wire_id'][-2:]} Belt and Brake (Key In)", "#38bdf8"))
    if speed:
        tags.append(("TAG-SPEED", 286, rows[4] - gap, f"{speed[0]['wire_id']}/{speed[-1]['wire_id'][-2:]} Fan Speed", "#94a3b8"))
    if mid == "d03":
        stows = [w for w in wires if w["from_component"] == "STOW1" and w["to_component"] == "MCU1"]
        tags.append(("TAG-STOW", 286, rows[4] - gap, f"{stows[0]['wire_id']}/{stows[-1]['wire_id'][-2:]} Deck NO+NC", "#94a3b8"))
    tags.append(("TAG-STATUS", 616, my + 50, f"{relay_status[0]['wire_id']}..{relay_status[-1]['wire_id'][-2:]}", "#94a3b8"))
    for n, (a, b, label) in enumerate(diagram["mechanical"], start=1):
        tags.append((f"TAG-LK{n}", boxes[a][0] + _BOX_W / 2, boxes[b][1] - gap, label, "#22c55e"))
    for tag_id, cx, cy, label, color in tags:
        svg.extend(_svg_wire_tag(tag_id=tag_id, cx=cx, cy=cy, text=label, stroke=color))

    top = bottom + 10
    svg.append(f'<rect x="16" y="{top}" width="{width - 32}" height="122" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>')
    text(32, top + 24, "Ampacity Margin Rule: Every Wire >= 1.25x Max Circuit Load AND >= Branch Fuse Rating (75 C DIN Terminal / 105 C UL 1015 @ 40 C Ambient). Numbers on TB3 are its terminals.", 12.5, "#f8fafc", bold=True, mono=False)
    text(32, top + 46, diagram["gauges"], 10.5, "#cbd5e1")
    text(32, top + 70, diagram["warning"], 10.5, "#fca5a5")
    text(32, top + 96, "STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | veterinary_or_animal_tested=false | hardware_status=unmeasured", 10, "#fde68a")


def render_harness_or_linkage_svg(manual: dict[str, Any]) -> str:
    """Render the wiring harness of a powered machine, or the D05 mechanical linkage."""
    mid = manual["machine_id"]
    W, H = (1320, 780) if mid == "d05" else (1532, _harness_bottom(manual) + 148)
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
        "<defs>",
        '<marker id="arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/></marker>',
        '<marker id="arr-red" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#ef4444"/></marker>',
        '<marker id="arr-sky" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/></marker>',
        '<marker id="arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#22c55e"/></marker>',
        '<marker id="arr-slate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8"/></marker>',
        "</defs>",
        f'<rect width="{W}" height="{H}" fill="#0b111b"/>',
        f'<rect x="16" y="14" width="{W - 32}" height="64" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>',
    ]

    if mid != "d05":
        _draw_harness(svg, manual, W)
    else:
        # D05 0 W pure mechanical linkage & stop-collar diagram
        svg.append(
            '<text x="32" y="40" fill="#f8fafc" font-family="ui-sans-serif,system-ui,sans-serif" font-size="18" font-weight="700">D05 Zero-Electronics Mechanical Linkage &amp; Stop-Collar Lockout Map (LK-D05-01..08 | 0 W)</text>'
        )
        svg.append(
            '<text x="32" y="62" fill="#86efac" font-family="ui-monospace,monospace" font-size="11">0 ELECTRICAL WIRES | 0 MOTORS | 0 FIRMWARE | Pure Mechanical Dog-Paced Slat-Mill + Keyed Ø90 mm Stop-Collar Lockout | Rev C</text>'
        )
        zones = [
            (20, 296, "ZONE 1: KINETIC SLAT DRIVE (0 W)", "#12241d", "#22c55e"),
            (348, 296, "ZONE 2: WEIGHT INTERLOCK &amp; EDDY", "#23151c", "#ef4444"),
            (676, 296, "ZONE 3: Ø90 COLLAR &amp; PEDAL CRANK", "#1e1b2e", "#f59e0b"),
            (1004, 296, "ZONE 4: SEALED PASSIVE ODOR TRAP", "#122230", "#38bdf8"),
        ]
        for zx, zw, zlbl, zfill, zcol in zones:
            svg.append(
                f'<rect x="{zx}" y="92" width="{zw}" height="500" rx="10" fill="{zfill}" stroke="{zcol}" stroke-opacity="0.55" stroke-width="1.4"/>'
            )
            svg.append(
                f'<text x="{zx + 14}" y="114" fill="{zcol}" font-family="ui-monospace,monospace" font-size="10.5" font-weight="700">{zlbl}</text>'
            )

        routes = [
            ("M 168 232 L 168 282", "#22c55e", "2.2", "", "arr-green"),
            ("M 36 184 L 26 184 L 26 403 L 168 403 L 168 428", "#22c55e", "2.2", "", "arr-green"),
            ("M 300 184 L 364 184", "#ef4444", "2.4", "", "arr-red"),
            ("M 496 232 L 496 282", "#ef4444", "2.4", "", "arr-red"),
            ("M 300 476 L 364 476", "#22c55e", "2.2", "", "arr-green"),
            ("M 628 330 L 656 330 L 656 184 L 692 184", "#ef4444", "2.6", "", "arr-red"),
            ("M 824 232 L 824 282", "#f59e0b", "2.4", "", "arr-amber"),
            ("M 824 428 L 824 378", "#f59e0b", "2.2", "", "arr-amber"),
            ("M 956 330 L 982 330 L 982 184 L 1020 184", "#38bdf8", "2.4", "", "arr-sky"),
            ("M 1152 232 L 1152 282", "#38bdf8", "2.2", "", "arr-sky"),
            ("M 1152 378 L 1152 428", "#38bdf8", "2.2", "", "arr-sky"),
        ]
        for d_path, col, sw, dash, mk in routes:
            svg.append(
                f'<path d="{d_path}" fill="none" stroke="{col}" stroke-width="{sw}"{dash} marker-end="url(#{mk})"/>'
            )

        nodes = [
            # Zone 1
            ("PAW_DRV", 36, 136, 264, 96, "Dog-Paced Curved Slat Deck", "42 TPE-Birch Slats (<= 3.5 mm)", "0 Motors | Instant Stop", "#132920", "#22c55e", False),
            ("GLIDE_R", 36, 282, 264, 96, "Twin Curved POM-C Rails", "180 mm Span (SF = 3.77x)", "Rev C Z=174 mm Tie-Bars", "#132920", "#22c55e", False),
            ("EDDY1", 36, 428, 264, 96, "C110 Copper Eddy Flywheel", "Ø190 x 6 mm | FJ-D05-03 4.0 Nm", "2.0 mm Caliper Air Gap", "#132920", "#22c55e", False),
            # Zone 2
            ("WT_SPR", 364, 136, 264, 96, "4x 25 N Deck-Weight Springs", "100 N Preload | >= 4 kg Trip", "Zero-Electronics Occupancy", "#2c161b", "#ef4444", False),
            ("CAM_LCK", 364, 282, 264, 96, "POM-C Interlock Latch Cam", "16 mm Neck | 10 CNC / 14 FDM", "FJ-D05-04 M6 @ 4.2 Nm", "#2c161b", "#ef4444", False),
            ("SHROUD1", 364, 428, 264, 96, "Vented Mesh Flywheel Shroud", "h=38 W/m^2K | <= 45 C @ 45 W", "Clears Stanchion (X=712)", "#1e293b", "#22c55e", False),
            # Zone 3
            ("COLLAR1", 692, 136, 264, 96, "Keyed Ø90 mm Stop Collar", "r=45 mm | 9.0 mm Overlap", "13.8x Shear SF @ 150 N", "#2b2113", "#f59e0b", False),
            ("PEDAL1", 692, 282, 264, 96, "Outboard 6061 Pedal Crank", "Ø18 mm Shaft at Z=152 mm", "Blocked <= 1 deg Occupied", "#2b2113", "#f59e0b", False),
            ("TORSION1", 692, 428, 264, 96, "Dual SS Torsion Return Springs", "Fail-Closed Snap <= 0.5 s", "Auto-Seals on Pedal Release", "#2b2113", "#f59e0b", False),
            # Zone 4
            ("DRUM1", 1020, 136, 264, 96, "Spring-Closed Rotary Drum", "6 mm EPDM Seal (36.7% Comp)", "TS-D05-05 Airtight Seat", "#132638", "#38bdf8", False),
            ("SIPHON1", 1020, 282, 264, 96, "Gravity Urine U-Trap Siphon", "35 mm Water Seal (343 Pa)", ">= 30 mm CTP-05 Min Head", "#132638", "#38bdf8", False),
            ("CHAR1", 1020, 428, 264, 96, "0.9 kg Charcoal Chimney", "0 CFM Passive Diffusion", "Tool-Free Cassette Swap", "#132638", "#38bdf8", False),
        ]
        for nid, x, y, w, h, title, s1, s2, fill, stroke, dashed in nodes:
            svg.extend(_svg_node_box(node_id=nid, x=x, y=y, w=w, h=h, title=title, sub1=s1, sub2=s2, fill=fill, stroke=stroke, dashed=dashed))

        tags = [
            ("TAG-LK01", 168, 257, "Slat Deck Support", "#22c55e"),
            ("TAG-LK02", 168, 403, "LK-D05-01 Roller->Eddy", "#22c55e"),
            ("TAG-LK04", 496, 257, "LK-D05-03/04 Latch Arc", "#ef4444"),
            ("TAG-LK05", 824, 257, "LK-D05-05 150N Lockout", "#f59e0b"),
            ("TAG-LK07", 824, 403, "LK-D05-07 <=0.5s Return", "#f59e0b"),
            ("TAG-LK08", 1152, 257, "LK-D05-08 Siphon Trap", "#38bdf8"),
            ("TAG-LK09", 1152, 403, "LK-D05-08 Charcoal Vent", "#38bdf8"),
        ]
        for tid, cx, cy, txt, col in tags:
            svg.extend(_svg_wire_tag(tag_id=tid, cx=cx, cy=cy, text=txt, stroke=col))

        svg.append(f'<rect x="16" y="608" width="{W - 32}" height="156" rx="10" fill="#131c2c" stroke="#334155" stroke-width="1.4"/>')
        svg.append('<text x="32" y="636" fill="#86efac" font-family="ui-sans-serif,system-ui,sans-serif" font-size="13" font-weight="700">ZERO-ELECTRONICS CONFIRMATION: 0 W | 0 Electrical Wires | 0 Batteries | 0 Firmware Failure Modes</text>')
        svg.append('<text x="32" y="662" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10.5">Fastener Torques: FJ-D05-01 4.5 Nm (Birch) | FJ-D05-02 3.5 Nm (H7 Sleeves) | FJ-D05-03 4.0 Nm (Flywheel) | FJ-D05-04 4.2 Nm (Latch) | FJ-D05-05 2.8 Nm (Guards)</text>')
        svg.append('<text x="32" y="688" fill="#cbd5e1" font-family="ui-monospace,monospace" font-size="10.5">FDM vs CNC Fit Note: d05_weight_interlock_latch_14mm (FDM PETG-CF) uses +4.0 mm wider clevis stack vs 10.0 mm CNC POM-C DXF plate.</text>')
        svg.append('<text x="32" y="714" fill="#fca5a5" font-family="ui-monospace,monospace" font-size="10.5">MECHANICAL SAFETY NOTE: Torsion-spring drum snapback &amp; 67.5 kg proof deadweights still require hand/eye protection &amp; human review.</text>')
        svg.append('<text x="32" y="742" fill="#fde68a" font-family="ui-monospace,monospace" font-size="10">STATUS BOUNDARY: simulation_only=true | physical_operation_authorized=false | manufacturing_release=false | veterinary_or_animal_tested=false | hardware_status=unmeasured</text>')

    svg.append("</svg>\n")
    xml_text = "\n".join(svg)
    ET.fromstring(xml_text)
    validate_no_host_paths(xml_text, manual["diagram_svg_path"])
    validate_no_currency(xml_text, manual["diagram_svg_path"])
    return xml_text


def _parts_section(parts: list[dict[str, Any]]) -> list[str]:
    """The electrical shopping list, and which of its parts the weight estimate already counts."""
    counted: dict[str, list[str]] = {}
    for row in parts:
        if row["counted_in"]:
            counted.setdefault(row["counted_in"], []).append(f"`{part_label(row['ids'])}`")
    weighed = "; ".join(f"{', '.join(names)} in `{cad_part}`" for cad_part, names in counted.items())
    return [
        "## Electrical Parts to Buy",
        "",
        "Each part is listed once. Check the relays, the main fuse and the thermal cutoff against "
        "[the buying notes](SAFETY_SCHEMATICS_AND_SUB_BOMS.md#4-buying-the-electrical-parts) before ordering. "
        "NO means normally open, and NC normally closed.",
        "",
        "| Part | What to Buy | Rating | Qty |",
        "|---|---|---|---:|",
        *(f"| `{part_label(row['ids'])}` | {row['item']} | {describe_rating(row['rating']) or '—'} | {row['qty_est']} |" for row in parts),
        "",
        f"- **Already in the weight estimate:** {weighed}. The other parts here are not counted.",
        "- **Not in this table:** the enclosure, DIN rail, wire, ferrules and connectors. Section 2 gives each wire's gauge and color, "
        "but no lengths.",
        "",
    ]


def _software_section(mid: str) -> list[str]:
    """The wash rules in words, with the loads and times from the reference code."""
    rules, folds = RULES[mid], mid == "d03"
    walks = mid in ("d02", "d06")
    is_d06 = mid == "d06"
    belt_name = "CONV_M" if is_d06 else "BELT_M"
    max_walk = "2.2 m/s" if is_d06 else "1.8 m/s"
    relays = "`KEST1`, `KSAFE1` and `KWALK1`" if walks else "`KEST1` and `KSAFE1`"
    visit_rule = (
        f"**Visit.** Only count a visit after `KSAFE1` or `KWALK1` has closed once since `KEST1` closed (so waiting between `RST1` #1 and `RST1` #2 after power-up or an E-stop never looks like a visit). "
        f"Once ready, count a visit when `KSAFE1` has read open for `{rules.visit_ms / 1000:g} s` while `KEST1` reads closed."
        if is_d06
        else f"**Visit.** Count one when `KSAFE1` has read open for `{rules.visit_ms / 1000:g} s` while `KEST1` reads closed"
        f"{' and `STOW1` shows the deck down' if folds else ''}. A reset opens `KSAFE1` for only about 1 s."
    )
    duties = [
        f"**Power-up.** Run nothing until {relays} have read open at the same time. One that never does has a wire jammed on. "
        "After a restart in mid-use, that means pressing the E-stop and `RST1`.",
        f"**Paired status wires.** Read both the `Y32` output and the NC auxiliary contact of {relays}"
        f"{' plus the NC and NO contacts of `STOW1`' if folds else ''}. If a pair reads the same (both high or both low), switch every output off immediately; "
        f"if the mismatch lasts `{SKEW_MS} ms` past contact stagger, latch a wire fault, forget any pending wash, light `LED1`, and run nothing until power is cycled.",
        f"**Command-relay EDM.** Read the forcibly-guided NO contact (`33-34`) of `KCMD1` and `KCMD2` against whether any load command is on. "
        f"While idle, refuse to start a load if either NO contact reads high; while commanding a load, both must close within `{SKEW_MS} ms`. "
        f"Any EDM mismatch lasting `{SKEW_MS} ms` (such as a dormant welded NC contact, broken coil/diode-OR, or stuck-ON driver) latches a fault, lights `LED1`, and holds every load off until power is cycled.",
        visit_rule,
        f"**Wash.** After a visit, wait until `KSAFE1` has read closed for `{rules.clear_ms / 1000:g} s`"
        + (" (after an operator checks the tunnel is clear and presses `RST1`)" if is_d06 else "")
        + f". Then run one wash: {in_words(rules)}. "
        + ("Drive the belt at `0.45 m/s`. " if walks else "") + "Never run the two steps together.",
        "**Interruption.** If `KSAFE1` opens during a wash, switch every command off. Run the whole wash again after the next wait.",
        f"**No surprise washes.** Forget the visit if `KEST1` opens{', the deck comes up' if folds else ''} or the power fails.",
    ]
    if walks:
        (low, high), (zero, full) = DIAL_SOUND_V, DIAL_TURN_V
        duties += [
            "**Blower.** Forget the visit if `FAN1` has stopped before the wash starts. A wash under way finishes."
            if is_d06
            else "**Blower and filter.** Forget the visit if `FAN1` has stopped or `DP1` shows a clogged filter before the wash starts. A wash under way finishes.",
            f"**Walk.** Run `{belt_name}` only while `KWALK1` reads closed, and only once `DIAL1` has read zero since it closed. "
            f"The dial then sets the speed, up to `{max_walk}`.",
            f"**Dial.** `{zero:g} V` or less is zero, and `{full:g} V` or more is full speed. Take a reading outside `{low:g}` to `{high:g} V` as zero too. "
            "That is how a broken or shorted wire reads.",
            "**Impossible reading.** Run nothing while `KSAFE1` and `KWALK1` both read closed. The walk key opens one as it closes the other, so a wire is jammed on.",
        ]
    duties.append("**Heater.** Switch it off at `36 °C`, and whenever `TEMP1` reads open or shorted.")
    if mid == "d01":
        duties.append(
            "**Fault light.** Light `LED1` while `FAN1` sends no speed pulses or a paired status-wire or EDM fault is latched. "
            "With only the blower stopped, the machine still washes; a latched wire or EDM fault stops everything."
        )
    elif mid == "d02":
        duties.append(
            "**Fault light.** Light `LED1` while `FAN1` sends no speed pulses, `DP1` shows a clogged filter, or a paired status-wire or EDM fault is latched. "
            "Blower or filter faults skip washes; a latched wire or EDM fault stops everything."
        )
    elif mid == "d06":
        duties.append(
            "**Fault light.** Light `LED1` while `FAN1` sends no speed pulses or a paired status-wire or EDM fault is latched. "
            "A stopped blower skips new washes; a latched wire or EDM fault stops everything until power is cycled."
        )
    else:
        duties.append(
            "**Fault light.** Light `LED1` whenever a paired status-wire or EDM fault is latched; the controller runs nothing until power is cycled."
        )
    return [
        "## 6. What the MCU1 Software Must Do",
        "",
        "[The reference code](../src/dog_machines/wash_controller.py) covers all of this but the heater and the light, and "
        "[a check](../src/dog_machines/wash_sweep.py) tries every order of events on it, including open and shorted status wires. It has never run on a controller. "
        "The times are guesses until a bench test sets them. The relays have to keep a dog safe without it.",
        "",
        *(f"- {duty}" for duty in duties),
        "",
    ]


def render_build_manual_markdown(manual: dict[str, Any], electrical_parts: list[dict[str, Any]]) -> str:
    code = manual["code"]
    mid = manual["machine_id"]
    is_powered = int(manual["electrical_wire_count"]) > 0
    rel_svg = manual["diagram_svg_path"].replace("docs/", "")
    rev_label = "Commercial Concept" if mid == "d06" else "Rev C"
    lines = [
        f"# {code} Step-by-Step Build & {'Wiring Harness' if is_powered else 'Mechanical Rigging'} Manual (`{manual['cad_revision']}` / {rev_label})",
        "",
        f"> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`, `bench_measurements: []`). This manual is an auditable engineering guide compiled directly from [`machines/{mid}/build-manual.json`](../machines/{mid}/build-manual.json) pending owner review.",
        "",
        f"> **Safety Warning:** {manual['mains_safety_warning']}",
        "",
        f"- **Power Architecture:** `{manual['power_architecture']}`",
        f"- **Electrical Wires:** **`{manual['electrical_wire_count']}`** · **Mechanical Linkages:** **`{len(manual['mechanical_linkages'])}`** · **Assembly Stages:** **`{len(manual['assembly_stages'])}`**",
        f"- **Printable Qualification Runbook:** [`{Path(manual['shop_checklist_md_path']).name}`]({Path(manual['shop_checklist_md_path']).name})",
        "",
        f"![{code} Harness & Linkage Diagram]({rel_svg})",
        "",
    ]

    if is_powered:
        first_w = manual["wiring_harness"][0]["wire_id"]
        last_w = manual["wiring_harness"][-1]["wire_id"]
        thermal_comp = "UVC_H" if mid == "d06" else ("MIST_V" if mid == "d03" else "WASH_V")
        lines.extend(_parts_section(electrical_parts))
        lines.extend(
            [
                "## 1. DIN Rail Terminal Block Map (`TB1`–`TB4`)",
                "",
                "| Block | Domain | Voltage Rating | Color Code | Terminals |",
                "|---|---|---|---|---|",
            ]
        )
        for tb in manual["terminal_blocks"]:
            tlist = ", ".join(f"`{t['terminal']}` ({t['signal']})" for t in tb["terminals"])
            lines.append(
                f"| **{tb['block_id']}** | `{tb['domain_id']}` | {tb['voltage_rating']} | {tb['color_code']} | {tlist} |"
            )

        lines.extend(
            [
                "",
                f"## 2. Point-to-Point Wiring Harness Schedule (`{first_w}`–`{last_w}`)",
                "",
                f"Every wire enforces **`ampacity >= 1.25×` circuit max current** AND **`ampacity >=` upstream branch fuse**, no `MCU1` wire on `TB3` or on a safety relay other than its status output, and `{thermal_comp}` strictly downstream of `TFUSE1`.",
                "",
                "| Wire ID | Net ID | From | Via | To | AWG (Ampacity) | Max I / Fuse | Color & Termination | Routing Note |",
                "|---|---|---|---|---|---|---:|---|---|",
            ]
        )
        for w in manual["wiring_harness"]:
            lines.append(
                f"| `{w['wire_id']}` | `{w['net_id']}` | `{w['from_component']}:{w['from_terminal']}` | `{w['via_terminal_block']}` | "
                f"`{w['to_component']}:{w['to_terminal']}` | `{w['awg']} AWG` (`{w['ampacity_a']:.1f} A`) | "
                f"`{w['circuit_max_current_a']:.2f} A` / `{w['fuse_id']} {w['fuse_rating_a']:.1f} A` | "
                f"{w['insulation_color']} · {w['termination']} | {w['routing_note']} |"
            )
    else:
        lines.extend(
            [
                "## 1. Zero-Electronics Confirmation (`0 W` / `0` Electrical Wires)",
                "",
                "- **`electrical_wire_count: 0`**, **`terminal_blocks: []`**, **`wiring_harness: []`** — verified fail-closed by `dog_machines.build_manual --check`.",
                "- All speed regulation, occupancy lockout, waste drum sealing, and odor trapping rely strictly on passive mechanical hardware.",
                "",
            ]
        )

    sec_lk = "3" if is_powered else "2"
    lines.extend(
        [
            "",
            f"## {sec_lk}. Mechanical Linkage & Preload Schedule",
            "",
            "| Linkage ID | Net ID | From -> To | Mechanism | Preload / Clearance | Tol / Joint | Verification |",
            "|---|---|---|---|---|---|---|",
        ]
    )
    for lk in manual["mechanical_linkages"]:
        ref_cell = (
            f"`{lk['tolerance_ref']}` / `{lk['fastener_ref']}`"
            if lk["tolerance_ref"] is not None or lk["fastener_ref"] is not None
            else "Unmodeled (commercial concept)"
        )
        lines.append(
            f"| `{lk['linkage_id']}` | `{lk['net_id']}` | `{lk['from_component']} -> {lk['to_component']}` | {lk['mechanism']} | "
            f"{lk['preload_or_clearance']} | {ref_cell} | {lk['verification_note']} |"
        )

    sec_ppg = "4" if is_powered else "3"
    lines.extend(
        [
            "",
            f"## {sec_ppg}. Pre-{'Power Multimeter' if is_powered else 'Test Mechanical'} Safety Gates",
            "",
            "| Gate ID | Gate Title | Instrument | Procedure | Pass Criterion |",
            "|---|---|---|---|---|",
        ]
    )
    for g in manual["pre_power_safety_gates"]:
        lines.append(
            f"| **{g['gate_id']}** | {g['title']} | {g['instrument']} | {g['check_procedure']} | {g['pass_criterion']} |"
        )

    sec_asm = "5" if is_powered else "4"
    lines.extend(
        [
            "",
            f"## {sec_asm}. Step-by-Step Assembly Sequence ({len(manual['assembly_stages'])} Stages)",
            "",
        ]
    )
    for stg in manual["assembly_stages"]:
        lines.append(f"### Stage {stg['stage_num']} (`{stg['stage_id']}`): {stg['title']}")
        lines.append("")
        has_meta = False
        if stg["dxf_plates"]:
            lines.append("- **DXF Plates:** " + ", ".join(f"`{p}.dxf`" for p in stg["dxf_plates"]))
            has_meta = True
        if stg["printable_parts"]:
            lines.append("- **Desktop-FDM STLs:** " + ", ".join(f"`{p}.stl`" for p in stg["printable_parts"]))
            has_meta = True
        if stg["fastener_joints"]:
            jtxt = "; ".join(
                f"**{j['joint_id']}** (`{j['qty']}x` {j['fastener_callout']} @ **`{j['recommended_torque_nm']:.1f} N·m`**)"
                for j in stg["fastener_joints"]
            )
            lines.append(f"- **Fastener Torques (synced to `bench-prototype-pack.json`):** {jtxt}")
            has_meta = True
        if stg["tolerance_checks"]:
            ttxt = "; ".join(
                f"**{t['stack_id']}** (nom `{t['nominal_mm']:.3f} mm`, WC `[{t['wc_range_mm'][0]:.3f}, {t['wc_range_mm'][1]:.3f}] mm`)"
                for t in stg["tolerance_checks"]
            )
            lines.append(f"- **Tolerance Checks:** {ttxt}")
            has_meta = True
        if has_meta:
            lines.append("")
        for idx, step in enumerate(stg["instructions"], start=1):
            lines.append(f"{idx}. {step}")
        lines.append("")

    if is_powered:
        lines.extend(_software_section(mid))
    lines.extend(
        [
            "## Verification Command",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.build_manual --check",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_host_paths(out, manual["manual_md_path"])
    validate_no_currency(out, manual["manual_md_path"])
    return out


def render_shop_checklist_markdown(manual: dict[str, Any]) -> str:
    code = manual["code"]
    mid = manual["machine_id"]
    is_powered = int(manual["electrical_wire_count"]) > 0
    is_commercial = mid == "d06"
    sync_hdr = (
        "## `CTP-01`–`CTP-06` Unmanned Commercial Protocols (Synced to `machines/d06/safety-wiring.json`)"
        if is_commercial
        else "## `CTP-01`–`CTP-06` Unmanned Bench Protocols (Synced to `bench_logs/" + f"{mid}_ctp_template.json`)"
    )
    lines = [
        f"# {code} Printable Shop Qualification Checklist (`CTP-01`–`CTP-06`, Unmanned Bench Only)",
        "",
        f"> **Honest Status Boundary:** Unmanned bench qualification runbook only (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: unmeasured`). Even a `6/6 PASS` bench run **never** authorizes live-animal operation.",
        "",
        "## Pre-Run Sign-Off Header",
        "",
        "- [ ] **Zero live dogs present** in test area (`zero_live_dogs_confirmed: true`)",
        f"- [ ] All Pre-{'Power Multimeter' if is_powered else 'Test Mechanical'} Safety Gates passed (`{manual['pre_power_safety_gates'][0]['gate_id']}`..`{manual['pre_power_safety_gates'][-1]['gate_id']}`)",
        *(
            [
                "- [ ] **Qualified commercial electrician pre-energization sign-off** (240 V AC GFCI washdown feed, 48 V/24 V isolation, & UV-C containment): `____________________` (License/ID)"
            ]
            if is_commercial
            else []
        ),
        "- **Operator ID:** `____________________` · **Date (UTC):** `____-__-__` · **Build Serial:** `____________`",
        "- **Calibrated Instruments Used:** `____________________________________________________________`",
        "",
        sync_hdr,
        "",
    ]

    for proto in manual["shop_checklist"]:
        fx = ", ".join(f"`{f}`" for f in proto["rig_fixtures"]) or "none"
        if "fixture_blocker" in proto:
            fx += f". **{proto['fixture_blocker']}**"
        lines.extend(
            [
                f"### [ ] {proto['test_id']}: {proto['title']}",
                "",
                f"- **Target Criteria:** {humanize_criteria_text(str(proto['target_criteria']))}",
                f"- **Verified Components:** " + ", ".join(f"`{c}`" for c in proto["verified_components"]),
                f"- **OpenSCAD Bench Rig Fixtures:** {fx}",
                f"- **Calibrated Instruments:** {proto['calibrated_instruments']}",
                "",
                "| Check | Metric ID | Rule & Limit | Unit | Measured Value | Pass/Fail |",
                "|---|---|---|---|---|---|",
            ]
        )
        for m in proto["metrics"]:
            lim = str(m["limit"])
            lines.append(
                f"| `[ ]` | `{m['metric_id']}` ({m['label']}) | `{m['kind']}` `{lim}` | `{m['unit']}` | `________` | `[ ] P / [ ] F` |"
            )
        lines.append("")

    if is_commercial:
        lines.extend(
            [
                "## Commercial Qualification Boundary",
                "",
                "D06 is a Tier C commercial concept study with no residential `bench_intake` template (`bench_logs/d06_ctp_template.json` is intentionally omitted). "
                "Record measured commercial bench values, qualified electrician sign-off, and independent UV-C radiometry separately; no bench run authorizes live-animal use.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "## Deterministic Fail-Closed Grading Command",
                "",
                "Copy the blank template, enter your measured bench values and instrument serials, and grade:",
                "",
                "```bash",
                f"PYTHONPATH=src python3 -m dog_machines.bench_intake --template --machine {mid} --out /tmp/{mid}_bench_run1.json",
                f"PYTHONPATH=src python3 -m dog_machines.bench_intake --grade /tmp/{mid}_bench_run1.json",
                "# Exit codes: 0 = PASS (6/6), 2 = FAIL (>= 1 limit missed), 3 = INCOMPLETE (blank metrics remain)",
                "```",
                "",
            ]
        )
    out = "\n".join(lines)
    validate_no_host_paths(out, manual["shop_checklist_md_path"])
    validate_no_currency(out, manual["shop_checklist_md_path"])
    return out


def write_all_build_manuals(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    ctx = _load_shared_context(root)
    out: dict[str, dict[str, Any]] = {}
    (root / "docs" / "manuals").mkdir(parents=True, exist_ok=True)
    for mid in BUILD_MANUAL_MACHINES:
        manual = build_machine_manual(mid, root, ctx=ctx)
        write_json_clean(root / "machines" / mid / "build-manual.json", manual)
        (root / manual["diagram_svg_path"]).write_text(
            render_harness_or_linkage_svg(manual), encoding="utf-8"
        )
        (root / manual["manual_md_path"]).write_text(
            render_build_manual_markdown(manual, ctx["sub_boms"][mid]["electrical_parts"]), encoding="utf-8"
        )
        (root / manual["shop_checklist_md_path"]).write_text(
            render_shop_checklist_markdown(manual), encoding="utf-8"
        )
        out[mid] = manual
    return out


def validate_all_build_manuals(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    ctx = _load_shared_context(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in BUILD_MANUAL_MACHINES:
        jpath = root / "machines" / mid / "build-manual.json"
        if not jpath.exists():
            raise SchemaValidationError(f"Missing machines/{mid}/build-manual.json")
        actual = validate_build_manual(loads_strict_json(jpath), mid, root, ctx=ctx)
        expected = build_machine_manual(mid, root, ctx=ctx)
        if actual != expected:
            raise SchemaValidationError(f"machines/{mid}/build-manual.json drifted from canonical generator")

        svg_path = root / actual["diagram_svg_path"]
        exp_svg = render_harness_or_linkage_svg(actual)
        if not svg_path.exists() or svg_path.read_text(encoding="utf-8") != exp_svg:
            raise SchemaValidationError(f"{actual['diagram_svg_path']} drifted from build-manual.json")
        ET.fromstring(exp_svg)

        md_path = root / actual["manual_md_path"]
        exp_md = render_build_manual_markdown(actual, ctx["sub_boms"][mid]["electrical_parts"])
        if not md_path.exists() or md_path.read_text(encoding="utf-8") != exp_md:
            raise SchemaValidationError(f"{actual['manual_md_path']} drifted from build-manual.json")

        chk_path = root / actual["shop_checklist_md_path"]
        exp_chk = render_shop_checklist_markdown(actual)
        if not chk_path.exists() or chk_path.read_text(encoding="utf-8") != exp_chk:
            raise SchemaValidationError(f"{actual['shop_checklist_md_path']} drifted from build-manual.json")

        out[mid] = actual
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build or verify D01-D06 step-by-step build manuals, harness/linkage SVGs, and shop checklists."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="Generate build-manual.json, SVGs, manuals & checklists.")
    mode.add_argument("--check", action="store_true", help="Fail-closed verification of all build-manual artifacts.")
    args = parser.parse_args(argv)

    root = repo_root_from_module()
    if args.build:
        ms = write_all_build_manuals(root)
        print(
            f"Generated D01 ({ms['d01']['electrical_wire_count']} wires, {len(ms['d01']['assembly_stages'])} stages), "
            f"D02 ({ms['d02']['electrical_wire_count']} wires, {len(ms['d02']['assembly_stages'])} stages), "
            f"D03 ({ms['d03']['electrical_wire_count']} wires, {len(ms['d03']['assembly_stages'])} stages), "
            f"D04 ({ms['d04']['electrical_wire_count']} wires, {len(ms['d04']['assembly_stages'])} stages), "
            f"D05 ({ms['d05']['electrical_wire_count']} wires, {len(ms['d05']['mechanical_linkages'])} linkages, "
            f"{len(ms['d05']['assembly_stages'])} stages) & "
            f"D06 ({ms['d06']['electrical_wire_count']} wires, {len(ms['d06']['assembly_stages'])} stages) "
            "build manuals, SVGs, and shop checklists"
        )
        return 0
    ms = validate_all_build_manuals(root)
    print(
        f"Build manuals, harness/linkage SVGs & shop checklists parity PASS "
        f"(D01: {ms['d01']['electrical_wire_count']} wires/4 TBs/7 stages; "
        f"D02: {ms['d02']['electrical_wire_count']} wires/4 TBs/8 stages; "
        f"D03: {ms['d03']['electrical_wire_count']} wires/4 TBs/7 stages; "
        f"D04: {ms['d04']['electrical_wire_count']} wires/4 TBs/7 stages; "
        f"D05: 0 wires/{len(ms['d05']['mechanical_linkages'])} linkages/7 stages; "
        f"D06: {ms['d06']['electrical_wire_count']} wires/4 TBs/6 stages; hardware unmeasured)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
