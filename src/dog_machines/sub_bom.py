"""Zero-dependency reconciled hardware sub-BOM builder and validator (D01-D06).

Generates and validates ``machines/d01..d06/sub-bom.json`` with strict mass
reconciliation against ``machines/<id>/profile.json``, grouping OpenSCAD-modeled
assemblies into four procurement/fabrication categories while separating
explicitly unmodeled COTS fasteners, bearings, and seals (``cad_modeled: false``).
Electrical parts have their own list, keyed by their names in the wiring diagram.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from dog_machines.belts import BELTS, D02_ROLLERS_KG, D06_ROLLERS_KG, Belt
from dog_machines.deck_switches import OPENS_MM, PIECES, switch_count
from dog_machines.ledger import (
    EXPECTED_MACHINE_IDS,
    loads_strict_json,
    repo_root_from_module,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.scad_pipeline import REQUIRED_PART_NAMES
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)

SUB_BOM_SCHEMA = "dog-walk-potty-machines/machine-sub-bom/1"
MASS_RECONCILIATION_TOLERANCE_KG = 0.05  # profiles give weights to 0.1 kg

SUB_BOM_CATEGORIES: tuple[str, ...] = (
    "fabricated_structural",
    "printable_petg_pom",
    "cots_hardware_and_drive",
    "soft_contact_and_consumables",
)

# Parts that read the same on every machine that uses them.
SHARED_ITEMS: dict[str, str] = {
    "AC_GFCI": "120 V AC power cord with a GFCI plug",
    "KEST1": "Dual-channel force-guided E-stop relay with a monitored manual start",
    "RST1": "Reset button that springs back when released",
    "KWALK1": "Dual-channel force-guided belt relay with a start loop",
    "WKEY1": "Walk key on a cord, and the socket it plugs into",
    "TFUSE1": "Bimetallic thermal cutoff that stays open after a trip",
    "MCU1": "Controller board with an isolated 24 V to 5 V converter, and an optocoupler for every signal to or from the 24 V side",
    "KCMD1": "IEC 61810-3 Class A force-guided relay that senses every command, blocks restarts in series with KCMD2, and reports NO EDM to MCU1",
    "TEMP1": "10 kΩ NTC thermistor on the rinse heater, accurate to 0.5 °C at 36 °C",
    "DP1": "Adjustable pressure switch across the carbon filter, with a contact that opens as the filter clogs",
    "DIAL1": "Walk speed dial, a 10 kΩ linear potentiometer with a 1.2 kΩ resistor at each end",
    "LED1": "LED panel light for a status-wire or EDM fault",
}


def _slats(machine_id: str, name: str, material: str, description: str, **extra: Any) -> dict[str, Any]:
    """The slats that go all the way round the belt."""
    belt: Belt = BELTS[machine_id]
    return {
        "name": name, "scad_part": "belt", "material": material, "qty": belt.slats, "unit_mass_kg": belt.slat_kg,
        "moving": True, "description": f"{description}. {belt.slats} close the loop", **extra,
    }


def _part(
    ids: str, item: str | None = None, qty_est: int = 1, *, counted_in: str | None = None, **rating: Any
) -> dict[str, Any]:
    """One row to buy, under its names in the wiring diagram. ``counted_in`` is the CAD part that already weighs it."""
    return {
        "ids": ids.split(),
        "item": item or SHARED_ITEMS[ids],
        "qty_est": qty_est,
        "rating": rating,
        "counted_in": counted_in,
    }


def _deck_switches(machine_id: str, also: str = "") -> dict[str, Any]:
    """The switches that hold up the deck. With ``also``, they come as one set with another sensor."""
    under = " and ".join(f"four under the {piece.name}" for piece in PIECES[machine_id])
    item = f"prung deck switches, each on an aluminum angle, with a pointed plunger, two NC contacts and an adjustable spring: {under}"
    return _part(
        "OCC1", f"Set: s{item}, {also}" if also else f"S{item}", 1 if also else switch_count(machine_id),
        nc=2, opens_kg={piece.name: piece.trip_kg for piece in PIECES[machine_id]},
    )


def _electrical_parts(
    *,
    power_unit: str,
    psu_a: float,
    fuse_a: list[float],
    terminals: list[int],
    estop_a: float,
    safety_a: list[float],
    switches: list[dict[str, Any]],
    loads: list[dict[str, Any]],
    brake_a: float | None = None,
    start_loops: int = 1,
    cutoff_in: str | None = None,
) -> list[dict[str, Any]]:
    """The electrical parts of D01-D04. build_manual checks every rating against the wire harness.

    ``power_unit`` is the CAD part that weighs PSU1 and KSAFE1. The last contact in ``safety_a`` feeds the cutoff,
    and ``brake_a`` adds one after it.
    """
    contacts_a = [*safety_a, *([brake_a] if brake_a else [])]
    fuses = {f"F{n}": amps for n, amps in enumerate(fuse_a, start=1)}
    blocks = {f"TB{n}": count for n, count in enumerate(terminals, start=1)}
    return [
        _part("AC_GFCI", min_a=fuses["F1"], at="120 V AC"),
        _part("PSU1", "IEC Class II power supply with a 24 V DC SELV output", counted_in=power_unit, min_a=psu_a),
        _part(" ".join(fuses), "DIN-rail fuse holders with fuses. F1 is on 120 V AC, the rest on 24 V DC",
              len(fuses), fuse_a=fuses),
        _part(" ".join(blocks), "DIN-rail terminals, plus a 0 V bridge bar for TB4", sum(terminals), terminals=blocks),
        _part("KEST1", no=3, nc=1, contacts_a={"13-14": estop_a}, status_a=0.01),
        _part("RST1", no=1),
        _part("KSAFE1", "Dual-channel force-guided safety relay with a start loop and a start delay", counted_in=power_unit,
              no=len(contacts_a), nc=1, contacts_a=dict(zip(("13-14", "23-24", "33-34", "43-44"), contacts_a)), status_a=0.01, start_delay_ms=1000),
        *switches,
        _part("TFUSE1", counted_in=cutoff_in, min_a=safety_a[-1], trip_c=40),
        _part("TEMP1"),
        _part("MCU1", max_a=0.25),
        _part("KCMD1 KCMD2", "IEC 61810-3 Class A force-guided relays that sense every command, block restarts in series, and report NO EDM contacts to MCU1", 2, no=1, nc=start_loops),
        *loads,
    ]


def part_label(ids: list[str]) -> str:
    """Name a row by its part, or by both ends of a run such as F1-F7."""
    return ids[0] if len(ids) == 1 else f"{ids[0]}-{ids[-1]}"


def describe_rating(rating: dict[str, Any]) -> str:
    """Say what a part must be rated for, as printed in the build manuals and cut schedules."""
    at_default = rating.get("at", "24 V DC")
    at = f" at {at_default}"
    count = rating.get("no", 0) + rating.get("nc", 0)
    kinds = " + ".join(f"{rating[k]} {k.upper()}" for k in ("no", "nc") if k in rating)
    text = [f"{kinds} contact{'s' if count > 1 else ''}"] if kinds else []
    if "contacts_a" in rating:
        contacts_at = rating.get("contacts_at", {})
        if contacts_at:
            text.append(
                "at least "
                + ", ".join(
                    f"{amps:g} A on {name} at {contacts_at.get(name, at_default)}"
                    for name, amps in rating["contacts_a"].items()
                )
            )
        else:
            text.append("at least " + ", ".join(f"{amps:g} A on {name}" for name, amps in rating["contacts_a"].items()) + at)
    if "opens_kg" in rating:
        kg = " or ".join(f"{kg:g} kg ({name})" for name, kg in rating["opens_kg"].items())
        text.append(f"opens within {OPENS_MM:g} mm of travel at {kg} more than the deck's own weight")
    if "status_a" in rating:
        text.append(f"status output for {rating['status_a']:g} A, on while the contacts are closed")
    if "min_a" in rating:
        if "min_48v_a" in rating:
            text.append(f"at least {rating['min_a']:g} A{at} and {rating['min_48v_a']:g} A at 48 V DC")
        else:
            text.append(f"at least {rating['min_a']:g} A{at}")
    if "max_a" in rating:
        text.append(f"draws at most {rating['max_a']:g} A{at}")
    if "start_delay_ms" in rating:
        text.append(f"start delay at least {rating['start_delay_ms']} ms")
    if "trip_c" in rating:
        text.append(f"opens by {rating['trip_c']} °C")
    if "grip_ms" in rating:
        text.append(f"grips within {rating['grip_ms']} ms of losing power")
    if "fuse_a" in rating:
        text.append(", ".join(f"{name} {amps:g} A" for name, amps in rating["fuse_a"].items()))
    if "terminals" in rating:
        text.append(", ".join(f"{name} {n}" for name, n in rating["terminals"].items()))
    return "; ".join(text)


# Exact part catalogs for each machine; sum of (qty * unit_mass_kg) reconciles to profile estimated_mass_kg.
MACHINE_SUB_BOM_DATA: dict[str, dict[str, Any]] = {
    "d01": {
        "parts": {
            "fabricated_structural": [
                {"name": "chassis_aluminum_extrusion_frame", "scad_part": "frame", "material": "aluminum_6061_t6", "qty": 1, "unit_mass_kg": 19.06, "moving": False, "description": "3030 aluminum base rails, vertical stanchions, front entry ramp, and stationary front harness-tether arch"},
                {"name": "rear_slotted_potty_relief_grate", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 2.54, "moving": False, "description": "Removable 304 stainless slotted relief grate above rear rotary trapdoor"},
                {"name": "potty_dock_tray", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 3.24, "moving": False, "description": "3 mm tray that carries the relief grate on four deck switches, with 19 mm ribs under its sides and rear and six more under the grate"},
                {"name": "belt_side_plates", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 0.92, "moving": False, "description": "6 mm plates that carry the rollers, tie-bars and hoods, so the whole belt rests on four deck switches"},
                {"name": "carbon_plenum_housing_shell", "scad_part": "frame", "material": "aluminum_5052", "qty": 1, "unit_mass_kg": 3.8, "moving": False, "description": "Rear sheet-aluminum negative-pressure carbon filter bulkhead enclosure"},
                {"name": "sloped_rear_sump_funnel_pan", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 3.2, "moving": False, "description": "Hydrophobic sloped under-dock funnel feeding urine bottle and waste chute"},
            ],
            "printable_petg_pom": [
                {"name": "slat_belt_edge_shroud_tracks", "scad_part": "belt", "material": "pom_c_acetal", "qty": 2, "unit_mass_kg": 0.65, "moving": False, "description": "8 mm low-friction POM-C anti-pinch tracks on the belt side plates, enclosing the slat ends"},
                {"name": "rotary_odor_drum_end_flanges", "scad_part": "potty_gate", "material": "petg_cf", "qty": 1, "unit_mass_kg": 2.9, "moving": True, "description": "Cylindrical gasketed rotary odor trapdoor drum and sealing flanges"},
                {"name": "radial_blower_impeller_rotor", "scad_part": "odor_fan", "material": "petg_cf", "qty": 1, "unit_mass_kg": 0.6, "moving": True, "description": "Balanced 6-blade radial centrifugal impeller rotor (45 CFM target)"},
                {"name": "sealed_waste_drawer_tub", "scad_part": "waste_drawer", "material": "hdpe_food_grade", "qty": 1, "unit_mass_kg": 3.4, "moving": True, "description": "Slide-out sealed twist-bagger tub with perimeter silicone gasket groove"},
            ],
            "cots_hardware_and_drive": [
                {"name": "curved_slat_mill_drum_rollers", "ids": ["SPR_BRK"], "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 3.2, "moving": True, "description": "Machined front and rear aluminum slat-mill drum rollers with magnetic brake"},
                {"name": "rotary_gate_24v_gearmotor_and_brake", "scad_part": "potty_gate", "material": "steel_copper_assembly", "qty": 1, "unit_mass_kg": 2.2, "moving": True, "description": "24 V DC planetary gearmotor with spring-closed fail-safe position hold"},
                {"name": "wash_rinse_and_airknife_manifold", "scad_part": "wash_bar", "material": "stainless_304", "qty": 1, "unit_mass_kg": 3.1, "moving": True, "description": "Under-dock warm rinse nozzle rail, exit paw-rinse bar, and air-knife plenum"},
                {"name": "brushless_45cfm_blower_motor_and_psu", "scad_part": "odor_fan", "material": "steel_copper_assembly", "qty": 1, "unit_mass_kg": 2.8, "moving": False, "description": "24 V DC brushless blower drive, Class-II isolated PSU, and dual-channel safety relay"},
            ],
            "soft_contact_and_consumables": [
                _slats("d01", "elastomer_traction_walking_slats", "tpe_over_birch_slats", "Beveled birch slats with rubber treads and a <= 3.5 mm anti-claw gap"),
                {"name": "polycarbonate_rear_splash_shields", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 3, "unit_mass_kg": 1.94, "moving": False, "description": "Removable 600 mm leg-lift splash guards with drip curb: two 342 mm sides (1.47 kg each) and a 666 mm rear panel (2.88 kg)"},
                {"name": "activated_carbon_filter_cartridge", "scad_part": "odor_fan", "material": "pelletized_carbon_hepa", "qty": 1, "unit_mass_kg": 1.2, "moving": False, "description": "Replaceable 1.2 kg activated-carbon + pre-filter odor cartridge"},
                {"name": "twist_bag_cassette_and_urine_bottle", "scad_part": "waste_drawer", "material": "hdpe_ldpe", "qty": 1, "unit_mass_kg": 1.2, "moving": False, "description": "Multi-layer odor-barrier twist-bag refill ring and quick-disconnect urine bottle"},
            ],
        },
        "cots_fastener_schedule": [
            {"item": "M6x16 A4 stainless SHCS + 3030 T-nuts (chassis & stanchions)", "qty_est": 52, "cad_modeled": False},
            {"item": "6202-2RS sealed deep-groove ball bearings (slat rollers & rotary drum)", "qty_est": 6, "cad_modeled": False},
            {"item": "EPDM closed-cell silicone gasket cord (6 mm, rotary gate & drawer rim)", "qty_est": 2, "cad_modeled": False},
            {"item": "15 N calibrated magnetic breakaway clips (side guide tether rails)", "qty_est": 2, "cad_modeled": False},
            {"ids": ["SPR_BRK"], "item": "Stainless torsion return springs (close the rotary odor drum when GATE_M loses power)", "qty_est": 2, "cad_modeled": False},
        ],
        "electrical_parts": _electrical_parts(
            power_unit="brushless_45cfm_blower_motor_and_psu",
            psu_a=10.0, fuse_a=[5.0, 12.0, 3.0, 0.5, 1.0, 5.0, 10.0], terminals=[2, 34, 15, 5],
            estop_a=10.0, safety_a=[2.3, 8.3],
            switches=[
                _deck_switches("d01"),
                _part("PAW1", "Set: one latching E-stop button and one covered apron reed switch, each dual-NC", nc=2),
            ],
            loads=[
                _part("GATE_M", "Rotary drum gearmotor with an enable input", counted_in="rotary_gate_24v_gearmotor_and_brake", max_a=1.8),
                _part("WASH_V", "Normally closed rinse valve and its heater, switched by an enable input", max_a=6.6),
                _part("FAN1", "45 CFM brushless blower with an open-collector speed output", counted_in="brushless_45cfm_blower_motor_and_psu", max_a=1.0),
                _part("LED1", "LED panel light for a stopped blower, status-wire or EDM fault", max_a=0.02, at="5 V DC"),
            ],
        ),
        "assembly_sequence": [
            "1. Level the 3030 aluminum base rails on 4 rubber leveling pads and bolt crossbars, front entry ramp, and stationary front harness arch.",
            "2. Build the belt as one piece on its two side plates: the rollers in their 6202-2RS bearings, tie-bars, POM-C anti-pinch tracks, hoods and the 42 elastomer walking slats. Lower it onto its four deck switches.",
            "3. Mount the sloped rear sump funnel, rotary odor drum + 24 V gearmotor, under-dock rinse/air-knife bar, and slide-out twist-bagger + urine bottle drawer.",
            "4. Install the rear carbon filter housing, 45 CFM brushless impeller, replaceable 1.2 kg carbon cartridge, the removable slotted grate in its tray on four deck switches, and 600 mm splash shields.",
        ],
        "serviceability_notes": "All washdown components lift out tool-free from the rear relief dock; twist-bagger drawer and sealed urine bottle slide out from the -Y side without touching the walking slats.",
    },
    "d02": {
        "parts": {
            "fabricated_structural": [
                {"name": "enclosed_lower_sump_chassis_frame", "scad_part": "frame", "material": "aluminum_6061_t6", "qty": 1, "unit_mass_kg": 21.2, "moving": False, "description": "CNC 6 mm 6061-T6 side chassis skirts, front roller apron, rear anti-tip bracket tabs, and perimeter upper stanchions (0.00 kg overhead moving mass)"},
                {"name": "sloped_stainless_washdown_sump_pan", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 12.92, "moving": False, "description": "2 mm 304 stainless sloped under-deck washdown basin routing liquids to sealed graywater cassette"},
                {"name": "belt_side_plates", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 1.32, "moving": False, "description": "6 mm plates that carry the rollers, crossbars, hoods and scraper, so the whole belt rests on four deck switches"},
                {"name": "rear_carbon_plenum_baffle_box", "scad_part": "frame", "material": "aluminum_5052", "qty": 1, "unit_mass_kg": 4.2, "moving": False, "description": "Rear sheet-aluminum negative-pressure carbon filter plenum enclosure and mounting baffle"},
                {"name": "stainless_solid_waste_scraper_bar", "scad_part": "potty_gate", "material": "stainless_304", "qty": 1, "unit_mass_kg": 2.4, "moving": True, "description": "Under-deck 3 mm 304 stainless scraper blade and diversion pivot shaft"},
            ],
            "printable_petg_pom": [
                _slats("d02", "perforated_drainage_belt_slats", "pom_c_acetal", "Micro-perforated drainage slats (3.0 mm gap) with 3 longitudinal urine channels each"),
                {"name": "belt_drive_chain_guide_rails", "scad_part": "belt", "material": "pom_c_acetal", "qty": 2, "unit_mass_kg": 1.13, "moving": False, "description": "10 mm POM-C belt-edge wear strips and anti-pinch side rails on the belt side plates"},
                {"name": "sealed_bagger_and_graywater_drawer", "scad_part": "waste_drawer", "material": "hdpe_food_grade", "qty": 1, "unit_mass_kg": 3.9, "moving": True, "description": "Slide-out dual-compartment sealed bagger hopper and graywater cassette"},
                {"name": "radial_55cfm_blower_impeller", "scad_part": "odor_fan", "material": "petg_cf", "qty": 1, "unit_mass_kg": 0.7, "moving": True, "description": "Balanced 6-blade radial impeller rotor for continuous 55 CFM negative-pressure sump draw"},
            ],
            "cots_hardware_and_drive": [
                {"name": "soft_start_belt_rollers_and_drive", "scad_part": "belt", "material": "steel_aluminum_assembly", "qty": 2, "unit_mass_kg": D02_ROLLERS_KG / 2, "moving": True, "description": "Front/rear drive rollers with torque-limited soft-start 24 V brushless belt motor and spring brake"},
                {"name": "underdeck_warm_rinse_airknife_bar", "scad_part": "wash_bar", "material": "stainless_304", "qty": 1, "unit_mass_kg": 3.6, "moving": True, "description": "Under-deck warm rinse spray manifold, 40 C bimetallic cutoff heater block, and low-noise air-knife"},
                {"name": "safety_sto_psu_and_blower_drive", "scad_part": "odor_fan", "material": "steel_copper_assembly", "qty": 1, "unit_mass_kg": 3.4, "moving": False, "description": "24 V Class-II isolated PSU, dual-channel force-guided STO relay, and 55 CFM blower motor"},
            ],
            "soft_contact_and_consumables": [
                {"name": "stepped_polycarbonate_splash_guards", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 2, "unit_mass_kg": 3.85, "moving": False, "description": "One-piece side splash & pinch guards, 600 mm tall at the rear and 260 mm at the front"},
                {"name": "rear_splash_shield", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 1, "unit_mass_kg": 2.88, "moving": False, "description": "676 x 591 mm splash shield across the rear"},
                {"name": "activated_carbon_sump_cartridge", "scad_part": "odor_fan", "material": "pelletized_carbon_hepa", "qty": 1, "unit_mass_kg": 1.8, "moving": False, "description": "1.8 kg activated-carbon bed + washable mesh pre-filter cartridge"},
                {"name": "silicone_scraper_lip_and_bag_ring", "scad_part": "waste_drawer", "material": "silicone_ldpe", "qty": 1, "unit_mass_kg": 1.1, "moving": False, "description": "Food-grade silicone scraper wiper edge, twist-bag liner cassette, and quick-seal sump gasket"},
            ],
        },
        "cots_fastener_schedule": [
            {"item": "M6x20 A4 stainless button-head screws + flanged locknuts (side skirts & stanchions)", "qty_est": 64, "cad_modeled": False},
            {"item": "6204-2RS waterproof stainless ball bearings (perforated belt drum rollers)", "qty_est": 4, "cad_modeled": False},
            {"item": "ASTM-F2057 rear wall anti-tip stainless brackets + M8 masonry/stud lag anchors", "qty_est": 2, "cad_modeled": False},
            {"item": "Silicone O-ring & lip seals (wash manifold quick-disconnects & sump drawer perimeter)", "qty_est": 6, "cad_modeled": False},
        ],
        "electrical_parts": _electrical_parts(
            power_unit="safety_sto_psu_and_blower_drive",
            psu_a=12.0, fuse_a=[5.0, 15.0, 3.0, 0.5, 1.0, 10.0, 5.0, 10.0, 1.0, 2.0], terminals=[2, 47, 24, 9],
            estop_a=15.0, safety_a=[7.5, 3.2, 8.2], brake_a=1.6, start_loops=2, cutoff_in="underdeck_warm_rinse_airknife_bar",
            switches=[
                _part("KWALK1", no=2, nc=1, contacts_a={"13-14": 7.5, "23-24": 1.6}, status_a=0.01),
                _part("WKEY1", no=2, nc=2),
                _part("DIAL1"),
                _deck_switches("d02"),
                _part("PAW1", "Set: one latching E-stop button and two apron switches, front and rear, each dual-NC", nc=2),
            ],
            loads=[
                _part("BELT_M", "Soft-start, torque-limited brushless belt gearmotor with an enable input, a PWM speed input and an output that releases the brake while it runs",
                      counted_in="soft_start_belt_rollers_and_drive", max_a=6.0, contacts_a={"BRK_OUT": 1.6}),
                _part("SPR_BRK", "Spring-applied 8 N·m belt brake that needs power to release, with a varistor across its coil",
                      counted_in="soft_start_belt_rollers_and_drive", max_a=1.25, grip_ms=31),
                _part("LED1", "LED panel light for a stopped blower, clogged filter, status-wire or EDM fault", max_a=0.02, at="5 V DC"),
                _part("SCRP_M", "Scraper gearmotor with an enable input", max_a=2.5),
                _part("WASH_V", "Normally closed rinse valve and its heater, switched by an enable input", max_a=6.5),
                _part("FAN1", "55 CFM brushless blower with an open-collector speed output", counted_in="safety_sto_psu_and_blower_drive", max_a=1.2),
                _part("DP1", nc=1),
            ],
        ),
        "assembly_sequence": [
            "1. Bolt the CNC 6061-T6 lower side chassis plates onto the sloped 304 stainless sump pan, leveling feet, front anti-pinch roller apron, and rear ASTM anti-tip brackets.",
            "2. Install the slide-out dual-compartment bagger/graywater drawer and the under-deck warm-rinse + air-knife manifold below the belt return path.",
            "3. Build the belt as one piece on its two side plates: the rollers in their 6204-2RS bearings, crossbars, POM-C guide rails, soft-start 24 V belt drive with spring brake, hoods, stainless scraper bar and the 65 micro-perforated drainage slats. Lower it onto its four deck switches.",
            "4. Bolt on the rear carbon plenum baffle, 55 CFM impeller, 1.8 kg carbon cartridge, perimeter corner stanchions, and stepped 600 mm polycarbonate splash guards.",
        ],
        "serviceability_notes": "All scraping, rinsing, and air-knife drying stays strictly beneath the walking deck (0.00 kg overhead moving mass). Drawer slides out laterally for tool-free bag/graywater swap; side inspection hatches expose the rinse bar.",
    },
    "d03": {
        "parts": {
            "fabricated_structural": [
                {"name": "wall_mount_french_cleat_cabinet", "scad_part": "frame", "material": "aluminum_birch_composite", "qty": 1, "unit_mass_kg": 11.7, "moving": False, "description": "280 mm deep wall-stud French-cleat vertical cabinet with upper carbon scrubber bay"},
                {"name": "fold_down_deck_side_rails_and_legs", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 1, "unit_mass_kg": 7.6, "moving": True, "description": "Hinged fold-down slat-deck side rails and flip-down front leveling legs"},
                {"name": "rear_slotted_potty_grate_compact", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 1.28, "moving": False, "description": "Compact 200 mm stainless relief grate positioned cleanly ahead of cabinet face"},
                {"name": "potty_dock_tray", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 2.17, "moving": False, "description": "3 mm tray that carries the relief grate and the cowl on four deck switches, with 19 mm ribs under its sides and rear and six 12 mm ribs under the grate"},
                {"name": "belt_side_plates", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 0.73, "moving": True, "description": "6 mm plates that carry the rollers and hoods, so the whole belt rests on four deck switches inside the folding deck. A 20 x 3 mm strip along each covers the slot beside the belt"},
                {"name": "upper_cabinet_carbon_housing", "scad_part": "frame", "material": "aluminum_5052", "qty": 1, "unit_mass_kg": 2.4, "moving": False, "description": "Recessed vertical carbon scrubber housing inside upper wall cabinet"},
                {"name": "splash_pane_frames", "scad_part": "frame", "material": "stainless_304", "qty": 2, "unit_mass_kg": 1.11, "moving": False, "description": "Welded 30 x 15 x 1.5 mm tube frames. Each holds a fixed splash pane, a wing's hinge and a 32 x 26 mm M8 rubber buffer (140 N/mm, 910 N) where the folding deck stops"},
                {"name": "wing_stops_and_edge_strips", "scad_part": "belt", "material": "stainless_304", "qty": 2, "unit_mass_kg": 0.31, "moving": True, "description": "On each deck rail: a 230 mm upright and a foot with a 60 N magnet that hold the wing's front edge, and a soft strip that closes the gap under it"},
            ],
            "printable_petg_pom": [
                {"name": "compact_rotary_odor_drum", "scad_part": "potty_gate", "material": "petg_cf", "qty": 1, "unit_mass_kg": 2.0, "moving": True, "description": "Compact 28 mm radius silicone-gasketed rotary waste trapdoor drum"},
                {"name": "slide_out_gasketed_potty_drawer", "scad_part": "waste_drawer", "material": "hdpe_food_grade", "qty": 1, "unit_mass_kg": 2.5, "moving": True, "description": "Compact slide-out liner-sealed waste drawer and urine cartridge"},
                {"name": "cabinet_40cfm_radial_impeller", "scad_part": "odor_fan", "material": "petg_cf", "qty": 1, "unit_mass_kg": 0.5, "moving": True, "description": "Flush-mounted 40 CFM carbon scrubber impeller rotor"},
                {"name": "pom_deck_edge_guides", "scad_part": "belt", "material": "pom_c_acetal", "qty": 2, "unit_mass_kg": 0.46, "moving": False, "description": "8 mm POM-C slat end tracks on the belt side plates, preventing paw pinch"},
            ],
            "cots_hardware_and_drive": [
                {"name": "twin_pull_type_lift_springs_and_hinge", "ids": ["STRUT1"], "scad_part": "frame", "material": "steel_nitride", "qty": 2, "unit_mass_kg": 1.1, "moving": True, "description": "Pull-type gas springs above the deck, oil-damped, with their brackets and half of the hinge: 300 N pulled in, 200 mm stroke, 324 mm between pins when closed, Ø19 mm body"},
                {"name": "compact_slat_mill_rollers", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 1.8, "moving": True, "description": "Lightweight front/rear dog-paced drum rollers for <= 26 kg dogs"},
                {"name": "compact_mist_rinse_bar", "scad_part": "wash_bar", "material": "stainless_304", "qty": 1, "unit_mass_kg": 1.8, "moving": True, "description": "Compact mist-rinse manifold and wipe-pad rail"},
                {"name": "wall_cabinet_psu_sto_and_blower", "scad_part": "odor_fan", "material": "steel_copper_assembly", "qty": 1, "unit_mass_kg": 2.4, "moving": False, "description": "24 V isolated wall PSU, hardware STO occupancy relay, and 40 CFM blower drive"},
            ],
            "soft_contact_and_consumables": [
                _slats("d03", "compact_elastomer_walking_slats", "tpe_over_birch_slats", "Beveled walking slats (480 mm inner width, small/medium dogs <= 26 kg)"),
                {"name": "swing_in_500mm_splash_wings", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 2, "unit_mass_kg": 2.61, "moving": True, "description": "500 mm side splash panels, one sheet each, cut into a fixed 221 mm pane and a 516 mm wing that swings in behind the folding deck"},
                {"name": "hinge_groove_flap", "scad_part": "frame", "material": "rubber_stainless", "qty": 1, "unit_mass_kg": 0.28, "moving": True, "description": "Level cover over the 40 mm groove where the deck hinges: 2 mm rubber with a 1 mm stainless strip under it, screwed to the dock's cowl. It bends up as the deck folds"},
                {"name": "wing_hinges_and_edge_tubes", "scad_part": "safety_guard", "material": "stainless_304", "qty": 2, "unit_mass_kg": 0.65, "moving": True, "description": "For each wing: a 450 mm stainless piano hinge (40 mm wide open, 1.5 mm leaves, 4 mm pin), an aluminum backing strip, and 20 x 10 x 1.5 mm aluminum tubes along its bottom and front edges"},
                {"name": "wall_tower_carbon_cartridge", "scad_part": "odor_fan", "material": "pelletized_carbon_hepa", "qty": 1, "unit_mass_kg": 1.4, "moving": False, "description": "1.4 kg vertical activated-carbon + pre-filter tower cartridge"},
                {"name": "sealed_urine_cartridge_and_liners", "scad_part": "waste_drawer", "material": "hdpe_ldpe", "qty": 1, "unit_mass_kg": 0.9, "moving": False, "description": "Quick-swap sealed urine cartridge and gasketed waste drawer liners"},
            ],
        },
        "cots_fastener_schedule": [
            {"item": "M8x75 structural wood-stud lag bolts + washers (French-cleat wall anchors)", "qty_est": 8, "cad_modeled": False},
            {"item": "13 mm (M8) lift-spring ball studs + retaining clips", "qty_est": 4, "cad_modeled": False},
            {"item": "Fixed hinge brackets with flanged bronze bushings for the 12 mm hardened deck shaft", "qty_est": 2, "cad_modeled": False},
            {"ids": ["STRUT1"], "item": "Positive mechanical floor-latch detents", "qty_est": 2, "cad_modeled": False},
            {"item": "M4 stainless screws + rivet nuts (32 for the splash-wing hinges, 14 for the edge tubes)", "qty_est": 46, "cad_modeled": False},
            {"item": "M8x60 cross-bolts + washers + nyloc nuts (splash-pane frame posts)", "qty_est": 4, "cad_modeled": False},
            {"item": "60 N pot magnets with steel keepers (splash-wing catches)", "qty_est": 2, "cad_modeled": False},
        ],
        "electrical_parts": _electrical_parts(
            power_unit="wall_cabinet_psu_sto_and_blower",
            psu_a=8.0, fuse_a=[5.0, 10.0, 3.0, 0.5, 1.0, 5.0, 8.0], terminals=[2, 36, 17, 5],
            estop_a=10.0, safety_a=[1.9, 6.3],
            switches=[
                _deck_switches("d03"),
                _part("PAW1", "Set: one latching E-stop button and one covered apron reed switch, each dual-NC", nc=2),
                _part("STOW1", "Positive-opening 3NC+1NO fold switch at the deck hinge", nc=3, no=1),
            ],
            loads=[
                _part("GATE_M", "Rotary drum gearmotor with an enable input", max_a=1.5),
                _part("MIST_V", "Normally closed mist valve and its heater, switched by an enable input", max_a=5.0),
                _part("FAN1", "40 CFM brushless blower", counted_in="wall_cabinet_psu_sto_and_blower", max_a=0.9),
                _part("LED1", max_a=0.02, at="5 V DC"),
            ],
        ),
        "assembly_sequence": [
            "1. Anchor top and bottom French-cleat rails into verified wall studs and hang the 280 mm wall cabinet.",
            "2. Install the upper carbon filter housing, 40 CFM blower, 24 V STO controller, and 1.4 kg vertical carbon cartridge.",
            "3. Pin the hinged fold-down deck frame, twin pull-type lift springs and mechanical floor latch. Build the belt as one piece on its two side plates, set it on the four deck switches inside the frame and fit the clips that keep it there.",
            "4. Seat the relief grate in its tray on four deck switches, then the rotary trapdoor drum, mist-rinse bar and slide-out potty drawer, then fit the splash-pane frames and hang the swing-in 500 mm splash wings.",
        ],
        "serviceability_notes": "Folds to 757 mm from the wall, once both splash wings are swung in; stow-interlock NC switch cuts wash/gate power whenever deck is lifted. Strictly sized for small/medium dogs <= 26 kg.",
    },
    "d04": {
        "parts": {
            "fabricated_structural": [
                {"name": "acoustic_walkthrough_pod_shell", "scad_part": "frame", "material": "aluminum_5052", "qty": 1, "unit_mass_kg": 39.37, "moving": False, "description": "Semi-enclosed acoustic walk-through booth shell with 940 mm clear headroom and open +X entry portal: two 6 mm side frames (32.25 kg) with a 3 mm aluminum-composite roof and rear wall"},
                {"name": "heavy_gravity_base_and_basin", "scad_part": "frame", "material": "aluminum_6061_t6", "qty": 1, "unit_mass_kg": 17.5, "moving": False, "description": "Weighted base plinth with sloped washdown basin and lockable transport casters"},
                {"name": "roof_hepa_carbon_turret_housing", "scad_part": "frame", "material": "aluminum_5052", "qty": 1, "unit_mass_kg": 5.4, "moving": False, "description": "Top-mounted stationary dual-stage HEPA + 2.5 kg activated-carbon turret enclosure"},
                {"name": "booth_slotted_relief_grate", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 2.62, "moving": False, "description": "Self-rinsing 304 stainless rear relief grate"},
                {"name": "potty_dock_tray", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 4.61, "moving": False, "description": "3 mm tray that carries the relief grate on four deck switches and fills the plinth from the rear wall to the belt, with 19 mm ribs under its sides and rear and seven more under the grate"},
                {"name": "belt_side_plates", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 0.94, "moving": False, "description": "6 mm plates that carry the rollers, tie-bars and hoods, so the whole belt rests on four deck switches"},
                {"name": "doorway_trench_cover", "scad_part": "frame", "material": "aluminum_5052", "qty": 1, "unit_mass_kg": 0.23, "moving": False, "description": "3 mm sheet that slopes from the front hood to the doorway sill, over a trench 47 mm wide"},
            ],
            "printable_petg_pom": [
                {"name": "booth_rotary_odor_drum", "scad_part": "potty_gate", "material": "petg_cf", "qty": 1, "unit_mass_kg": 2.9, "moving": True, "description": "Silicone-gasketed rotary waste seal drum below booth grate"},
                {"name": "booth_sealed_waste_drawer", "scad_part": "waste_drawer", "material": "hdpe_food_grade", "qty": 1, "unit_mass_kg": 3.6, "moving": True, "description": "Slide-out sealed waste cassette and graywater tank drawer"},
                {"name": "rooftop_80cfm_impeller_and_louver", "ids": ["LOUV1"], "scad_part": "odor_fan", "material": "petg_cf", "qty": 1, "unit_mass_kg": 1.15, "moving": True, "description": "Overhead 80 CFM radial impeller and fail-open exhaust louver (1.15 kg overhead moving mass -> Tier B flag)"},
                {"name": "booth_belt_edge_shrouds", "scad_part": "belt", "material": "pom_c_acetal", "qty": 2, "unit_mass_kg": 0.66, "moving": False, "description": "8 mm anti-pinch POM-C tracks on the belt side plates"},
            ],
            "cots_hardware_and_drive": [
                {"name": "booth_slat_mill_drum_rollers", "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 3.4, "moving": True, "description": "Front/rear dog-paced drum rollers with quiet bearing blocks"},
                {"name": "booth_wash_and_warm_breeze_bar", "scad_part": "wash_bar", "material": "stainless_304", "qty": 1, "unit_mass_kg": 3.6, "moving": True, "description": "Wall-and-grate wash nozzle manifold plus low-noise warm breeze plenum"},
                {"name": "high_flow_80cfm_drive_and_sto_psu", "scad_part": "odor_fan", "material": "steel_copper_assembly", "qty": 1, "unit_mass_kg": 3.55, "moving": False, "description": "24 V isolated PSU, hardware STO safety relay, and 80 CFM brushless turret blower"},
            ],
            "soft_contact_and_consumables": [
                _slats("d04", "booth_elastomer_walking_slats", "tpe_over_birch_slats", "Quiet rubberized birch walking slats with <= 3.5 mm spacing"),
                {"name": "panoramic_side_windows", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 2, "unit_mass_kg": 3.38, "moving": False, "description": "Clear 810 x 580 mm side viewing panes"},
                {"name": "interior_760mm_splash_liners", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 2, "unit_mass_kg": 2.40, "moving": False, "description": "Washable 440 x 760 mm interior splash liners"},
                {"name": "dual_stage_hepa_2p5kg_carbon_bank", "scad_part": "odor_fan", "material": "pelletized_carbon_hepa", "qty": 1, "unit_mass_kg": 2.5, "moving": False, "description": "Heavy 2.5 kg activated-carbon + HEPA turret filter pack"},
                {"name": "sealed_tank_and_gasket_kit", "scad_part": "waste_drawer", "material": "hdpe_silicone", "qty": 1, "unit_mass_kg": 1.1, "moving": False, "description": "Sealed waste liner cartridge and acoustic door-trim gaskets"},
            ],
        },
        "cots_fastener_schedule": [
            {"item": "M6x25 stainless flange bolts + rivnuts (split-shell booth assembly)", "qty_est": 58, "cad_modeled": False},
            {"item": "Lockable polyurethane swivel transport casters (100 kg rating each)", "qty_est": 4, "cad_modeled": False},
            {"item": "Closed-cell acoustic foam lining tiles (washable sealed skin)", "qty_est": 8, "cad_modeled": False},
            {"ids": ["LOUV1"], "item": "Fail-open spring return louver damper (weight counted in rooftop_80cfm_impeller_and_louver)", "qty_est": 1, "cad_modeled": False},
            {"item": "Stainless torsion return springs (close the rotary odor drum when GATE_M loses power)", "qty_est": 2, "cad_modeled": False},
        ],
        "electrical_parts": _electrical_parts(
            power_unit="high_flow_80cfm_drive_and_sto_psu",
            psu_a=12.0, fuse_a=[6.0, 15.0, 4.0, 0.5, 1.0, 5.0, 10.0], terminals=[2, 32, 15, 5],
            estop_a=12.5, safety_a=[2.3, 9.4],
            switches=[
                _deck_switches("d04", "and one portal light beam with two safety outputs"),
                _part("PORT1", "Latching E-stop button beside the open portal", nc=2),
            ],
            loads=[
                _part("GATE_M", "Rotary drum gearmotor with an enable input", max_a=1.8),
                _part("WASH_V", "Normally closed wash valves and the rinse and breeze heater, switched by an enable input", max_a=7.5),
                _part("FAN1", "80 CFM brushless blower", counted_in="high_flow_80cfm_drive_and_sto_psu", max_a=2.0),
                _part("LED1", max_a=0.02, at="5 V DC"),
            ],
        ),
        "assembly_sequence": [
            "1. Level weighted base plinth on 4 lockable casters and mount the sloped washdown basin, rotary trapdoor, waste drawer, and wash bar.",
            "2. Build the belt as one piece on its two side plates: the rollers, tie-bars, POM-C anti-pinch tracks, hoods and 43 continuous-loop quiet elastomer slats. Lower it, and the relief grate in its tray, onto four deck switches each.",
            "3. Bolt the semi-enclosed acoustic arch shell over the base, sealing panoramic side windows and 760 mm interior splash liners.",
            "4. Seat the rooftop HEPA + 2.5 kg carbon turret housing, 80 CFM impeller, fail-open exhaust louver, and isolated 24 V STO controller.",
        ],
        "serviceability_notes": "Retains Tier B Conditional Home status honestly due to 119.8 kg total mass (> 80 kg) and 1.15 kg overhead impeller/louver mass (> 0.75 kg). Top filter turret lifts open without tools.",
    },
    "d05": {
        "parts": {
            "fabricated_structural": [
                {"name": "baltic_birch_sculpted_side_cheeks", "scad_part": "frame", "material": "baltic_birch_18mm_sealed", "qty": 2, "unit_mass_kg": 4.7, "moving": False, "description": "CNC 18 mm marine-sealed Baltic birch side frames with weight-saving cutouts and timber guide arches"},
                {"name": "birch_crossbars_and_rear_backboard", "scad_part": "frame", "material": "baltic_birch_18mm_sealed", "qty": 1, "unit_mass_kg": 5.8, "moving": False, "description": "Floor cross-ties, top front timber arch bar, and rear charcoal chimney backboard"},
                {"name": "passive_eddy_current_flywheel_disc", "ids": ["EDDY1"], "scad_part": "frame", "material": "copper_c110_6mm", "qty": 1, "unit_mass_kg": 2.9, "moving": True, "description": "6 mm C110 copper/aluminum passive magnetic eddy-current drag flywheel disc"},
                {"name": "stainless_slotted_relief_grate", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 3.8, "moving": False, "description": "3 mm 304 stainless CNC slotted rear potty grate"},
            ],
            "printable_petg_pom": [
                {"name": "mechanical_weight_interlock_latch", "ids": ["CAM_LCK"], "scad_part": "potty_gate", "material": "pom_c_acetal", "qty": 1, "unit_mass_kg": 0.9, "moving": True, "description": "10 mm CNC POM-C zero-electronics deck-weight latch cam blocking pedal when occupied"},
                {"name": "pedal_driven_rotary_odor_drum", "ids": ["PEDAL1", "DRUM1"], "scad_part": "potty_gate", "material": "petg_cf", "qty": 1, "unit_mass_kg": 2.6, "moving": True, "description": "Spring-closed silicone-gasketed rotary waste trapdoor drum + CNC 6061 foot-pedal crank arm"},
                {"name": "charcoal_lined_sealed_drop_bin", "scad_part": "waste_drawer", "material": "hdpe_food_grade", "qty": 1, "unit_mass_kg": 3.4, "moving": True, "description": "Slide-out gasketed drop bin + passive gravity urine siphon bottle"},
                {"name": "passive_charcoal_chimney_cartridge", "ids": ["CHAR1"], "scad_part": "odor_fan", "material": "petg_cf", "qty": 1, "unit_mass_kg": 1.8, "moving": False, "description": "0 W removable passive activated-carbon chimney housing (zero motor, zero impeller)"},
            ],
            "cots_hardware_and_drive": [
                {"name": "passive_slat_mill_drum_rollers", "ids": ["PAW_DRV"], "scad_part": "belt", "material": "aluminum_6061_t6", "qty": 2, "unit_mass_kg": 3.0, "moving": True, "description": "Free-spinning low-friction front/rear aluminum drum rollers with 42 dBA sealed bearings"},
                {"name": "manual_pull_squeegee_wash_cassette", "scad_part": "wash_bar", "material": "stainless_304", "qty": 1, "unit_mass_kg": 2.5, "moving": True, "description": "0 W hand-pull T-handle squeegee and spring-return manual rinse wiper bar"},
                {"name": "eddy_drag_magnet_caliper_bracket", "ids": ["EDDY1"], "scad_part": "frame", "material": "aluminum_neodymium", "qty": 1, "unit_mass_kg": 1.3, "moving": False, "description": "Thumb-screw adjustable permanent-magnet caliper creating smooth zero-wear eddy drag"},
            ],
            "soft_contact_and_consumables": [
                _slats("d05", "curved_elastomer_walking_slats", "tpe_over_birch_slats", "Curved dog-powered traction slats with <= 3.5 mm anti-pinch gap", ids=["PAW_DRV"]),
                {"name": "rear_590mm_polycarbonate_splash", "scad_part": "safety_guard", "material": "polycarbonate_6mm", "qty": 3, "unit_mass_kg": 1.85, "moving": False, "description": "6 mm polycarbonate splash shields around passive relief deck: two 348 mm sides (1.47 kg each) and a 614 mm rear panel (2.61 kg)"},
                {"name": "passive_charcoal_media_pack", "ids": ["CHAR1"], "scad_part": "odor_fan", "material": "pelletized_carbon", "qty": 1, "unit_mass_kg": 0.9, "moving": False, "description": "0.9 kg passive granular activated-carbon odor absorber media"},
                {"name": "urine_siphon_bottle_and_gaskets", "ids": ["CHAR1"], "scad_part": "waste_drawer", "material": "hdpe_silicone", "qty": 1, "unit_mass_kg": 0.6, "moving": False, "description": "Gravity siphon trap urine bottle and silicone trapdoor return gaskets"},
            ],
        },
        "cots_fastener_schedule": [
            {"item": "M6x40 stainless barrel bolts + threaded wood inserts (18 mm Baltic birch joints)", "qty_est": 44, "cad_modeled": False},
            {"item": "6202-2RS low-noise ABEC-5 ball bearings (42 dBA passive slat rollers & flywheel)", "qty_est": 6, "cad_modeled": False},
            {"ids": ["DRUM1"], "item": "Stainless torsion return spring (keeps rotary odor drum spring-closed when pedal released)", "qty_est": 2, "cad_modeled": False},
            {"ids": ["WT_SPR"], "item": "Compression deck-weight springs (25 N preload driving POM-C mechanical occupancy latch)", "qty_est": 4, "cad_modeled": False},
            {"item": "EPDM lip-seal strip (airtight mechanical trapdoor perimeter)", "qty_est": 2, "cad_modeled": False},
        ],
        "electrical_parts": [],
        "assembly_sequence": [
            "1. Join CNC 18 mm marine-sealed Baltic birch side cheeks with floor crossbars, leveling feet, timber guide arch, and rear backboard.",
            "2. Mount low-noise drum rollers, curved elastomer walking slats, and the C110 copper eddy-current flywheel with manual thumb-screw drag caliper.",
            "3. Install the 25 N deck-weight springs and POM-C mechanical occupancy latch cam linking deck deflection to the foot-pedal rotary trapdoor shaft.",
            "4. Seat the spring-closed rotary odor drum, stainless relief grate, manual T-pull squeegee bar, slide-out charcoal bin + siphon bottle, passive charcoal chimney, and 590 mm splash shields.",
        ],
        "serviceability_notes": "Zero motors, zero firmware, 0 W power draw: immune to electrical outages and ultra-quiet (~42 dBA). Owner steps on mechanical foot pedal (physically blocked while dog stands on deck) to cycle waste into sealed bin.",
    },
    "d06": {
        "parts": {
            "fabricated_structural": [
                {"name": "stainless_washdown_trough_chassis", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 62.0, "moving": False, "description": "Heavy-duty welded 304 stainless commercial trough (2100 x 940 mm) with bolted floor flanges and sanitary drain stub"},
                {"name": "stainless_tunnel_arch_ribs_canopy", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 34.5, "moving": False, "description": "Five structural stainless tunnel gantry arches, roof rails, and rear sanitize canopy"},
                {"name": "commercial_roof_exhaust_bank_shell", "scad_part": "frame", "material": "stainless_304", "qty": 1, "unit_mass_kg": 10.5, "moving": False, "description": "Rooftop 120 CFM commercial exhaust plenum and carbon bank enclosure"},
                {"name": "commercial_heavy_relief_grate", "scad_part": "frame", "material": "stainless_316", "qty": 1, "unit_mass_kg": 7.5, "moving": False, "description": "316 stainless heavy-breed slotted flush grate"},
            ],
            "printable_petg_pom": [
                _slats("d06", "heavy_perforated_conveyor_slats", "pom_c_acetal", "Heavy-duty perforated POM-C drainage conveyor slats rated for <= 65 kg giant breeds"),
                {"name": "commercial_rotary_flush_baffle", "scad_part": "potty_gate", "material": "stainless_pom_hybrid", "qty": 1, "unit_mass_kg": 4.8, "moving": True, "description": "38 mm radius flush-trough diversion drum and seal flanges"},
                {"name": "rooftop_120cfm_impeller_rotor", "scad_part": "odor_fan", "material": "glass_filled_nylon", "qty": 1, "unit_mass_kg": 1.6, "moving": True, "description": "135 mm radius centrifugal commercial exhaust rotor"},
            ],
            "cots_hardware_and_drive": [
                {"name": "commercial_conveyor_rollers_motor", "scad_part": "belt", "material": "stainless_copper_assembly", "qty": 1, "unit_mass_kg": D06_ROLLERS_KG, "moving": True, "description": "48 V DC industrial washdown gearmotor, 16 N*m 24 V spring-applied brake, and stainless drum rollers"},
                {"name": "plumbed_macerator_sump_cassette", "scad_part": "waste_drawer", "material": "stainless_316", "qty": 1, "unit_mass_kg": 7.5, "moving": True, "description": "Plumbed macerator hopper and sanitary P-trap drain coupling"},
                {"name": "hot_rinse_and_interlocked_uvc_hood", "ids": ["UV_SH"], "scad_part": "wash_bar", "material": "stainless_quartz_uvc", "qty": 1, "unit_mass_kg": 4.2, "moving": True, "description": "High-flow hot-rinse rail + overhead fail-closed shuttered UV-C sanitizer bar (4.20 kg overhead moving mass -> Tier C)"},
            ],
            "soft_contact_and_consumables": [
                {"name": "industrial_tunnel_viewing_panels", "scad_part": "safety_guard", "material": "polycarbonate_10mm", "qty": 2, "unit_mass_kg": 13.17, "moving": False, "description": "10 mm impact-resistant 1960 x 560 mm inspection and splash flank panels"},
                {"name": "commercial_3p2kg_carbon_bank", "scad_part": "odor_fan", "material": "pelletized_carbon_hepa", "qty": 1, "unit_mass_kg": 3.2, "moving": False, "description": "3.2 kg commercial activated-carbon + HEPA exhaust filter bank"},
            ],
        },
        "cots_fastener_schedule": [
            {"item": "M12x100 stainless concrete expansion anchor bolts (6 bolted commercial floor flanges)", "qty_est": 24, "cad_modeled": False},
            {"item": "2-inch sanitary P-trap flange & backflow preventer (facility sewer connection)", "qty_est": 1, "cad_modeled": False},
        ],
        "electrical_parts": [
            _part("AC_GFCI", "240 V AC commercial GFCI washdown breaker and feeder cord", min_a=10.0, at="240 V AC"),
            _part("PSU1", "240 V AC industrial safety PSU with isolated 48 V DC and 24 V DC outputs", min_a=20.0, min_48v_a=10.0),
            _part(
                "F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11",
                "DIN-rail fuse holders with fuses. F1 is on 240 V AC, F6 and F11 on 48 V DC, and the rest on 24 V DC",
                11,
                fuse_a={
                    "F1": 10.0, "F2": 15.0, "F3": 6.0, "F4": 1.0, "F5": 1.0,
                    "F6": 10.0, "F7": 15.0, "F8": 15.0, "F9": 1.0, "F10": 3.0, "F11": 10.0,
                },
            ),
            _part(
                "TB1 TB2 TB3 TB4",
                "DIN-rail terminals, plus a 24 V 0 V bridge bar for TB4 (separate from the 48 V 0 V conveyor return)",
                87,
                terminals={"TB1": 2, "TB2": 49, "TB3": 26, "TB4": 10},
            ),
            _part("KEST1", no=4, nc=1, contacts_a={"13-14": 9.4, "43-44": 15.0}, contacts_at={"13-14": "48 V DC"}, status_a=0.01),
            _part("RST1", "Dual-NO reset button that springs back when released (separate contact blocks for KEST1 and KSAFE1)", no=2),
            _part(
                "KSAFE1",
                "Dual-channel force-guided safety relay that a second press of RST1 closes",
                no=4, nc=1,
                contacts_a={"13-14": 9.4, "23-24": 12.5, "33-34": 12.5, "43-44": 1.9},
                contacts_at={"13-14": "48 V DC"},
                status_a=0.01,
            ),
            _part("KWALK1", no=2, nc=1, contacts_a={"13-14": 9.4, "23-24": 1.9}, contacts_at={"13-14": "48 V DC"}, status_a=0.01),
            _part("WKEY1", no=2, nc=2),
            _part("DIAL1"),
            _part("OCC1", "IP67 light curtain and floor weight pad, one pair for each end of the tunnel", 2, nc=2),
            _part("PULL1", "Emergency pull-cord switches, one for each end of the tunnel, each dual-NC", 2, nc=2),
            _part("TFUSE1", min_a=12.5, trip_c=40),
            _part("TEMP1"),
            _part("MCU1", max_a=0.5),
            _part("KCMD1 KCMD2", "IEC 61810-3 Class A force-guided relays that sense every command, block restarts in series, and report NO EDM contacts to MCU1", 2, no=1, nc=2),
            _part(
                "CONV_M",
                "48 V washdown conveyor gearmotor with an enable input, a PWM speed input and an isolated 24 V dry-contact output that releases the brake while it runs",
                counted_in="commercial_conveyor_rollers_motor",
                max_a=7.5, at="48 V DC", contacts_a={"BRK_OUT": 1.9}, contacts_at={"BRK_OUT": "24 V DC"},
            ),
            _part(
                "SPR_BRK",
                "Spring-applied 16 N·m conveyor brake that needs 24 V to release, with a varistor across its coil",
                counted_in="commercial_conveyor_rollers_motor",
                max_a=1.5, grip_ms=31,
            ),
            _part("LED1", "LED panel light for a stopped blower, status-wire or EDM fault", max_a=0.02, at="5 V DC"),
            _part("MAC_P", "Plumbed macerator pump and flush valve with an enable input", counted_in="plumbed_macerator_sump_cassette", max_a=10.0),
            _part("UVC_H", "UV-C lamp hood, and the hot-rinse valve and its trim heater, switched by an enable input", counted_in="hot_rinse_and_interlocked_uvc_hood", max_a=10.0),
            _part("FAN1", "120 CFM exhaust blower motor with an open-collector speed output", max_a=4.0),
        ],
        "assembly_sequence": [
            "1. Anchor the 2100 x 940 mm welded stainless trough to commercial floor concrete and couple the sanitary P-trap drain and macerator sump.",
            "2. Install industrial washdown conveyor rollers, 64 heavy POM-C perforated slats, flush diversion drum, and rear 316 stainless grate.",
            "3. Erect the five tunnel gantry arches, 10 mm polycarbonate inspection flank panels, hot-rinse rail, and fail-closed shuttered UV-C hood.",
            "4. Bolt the 120 CFM exhaust plenum bank, 3.2 kg carbon filter, dual light curtains, and emergency pull-cord safety stops.",
        ],
        "serviceability_notes": "Honest Tier C commercial kennel/daycare baseline: fails 760 mm interior doorway (940 mm wide) and requires dedicated sanitary plumbing + 240 V washdown electrical feed.",
    },
}


def build_sub_bom(machine_id: str, profile: dict[str, Any]) -> dict[str, Any]:
    """Construct a reconciled per-machine sub-BOM dictionary."""
    if machine_id not in MACHINE_SUB_BOM_DATA:
        raise SchemaValidationError(f"No sub-BOM metadata registered for {machine_id!r}")
    spec = MACHINE_SUB_BOM_DATA[machine_id]
    groups_out: dict[str, Any] = {}
    total_parts = 0
    total_mass = 0.0
    cat_counts: dict[str, int] = {}

    for cat in SUB_BOM_CATEGORIES:
        raw_parts = spec["parts"][cat]
        norm_parts: list[dict[str, Any]] = []
        cat_part_count = 0
        cat_mass = 0.0
        for p in raw_parts:
            qty = int(p["qty"])
            unit_m = float(p["unit_mass_kg"])
            line_m = round(qty * unit_m, 3)
            cat_part_count += qty
            cat_mass += line_m
            norm_parts.append(
                {
                    "name": str(p["name"]),
                    "scad_part": str(p["scad_part"]),
                    "material": str(p["material"]),
                    "qty": qty,
                    "unit_mass_kg": round(unit_m, 3),
                    "est_mass_kg": line_m,
                    "moving": bool(p["moving"]),
                    "cad_modeled": True,
                    "description": str(p["description"]),
                    **({"ids": list(p["ids"])} if "ids" in p else {}),
                }
            )
        cat_mass = round(cat_mass, 3)
        groups_out[cat] = {
            "part_count": cat_part_count,
            "est_mass_kg": cat_mass,
            "parts": norm_parts,
        }
        cat_counts[cat] = cat_part_count
        total_parts += cat_part_count
        total_mass += cat_mass

    total_mass = round(total_mass, 3)
    profile_mass = round(float(profile["dimensions"]["estimated_mass_kg"]), 3)

    payload: dict[str, Any] = {
        "schema": SUB_BOM_SCHEMA,
        "schema_version": 1,
        "machine_id": machine_id,
        "code": profile["code"],
        "display_name": profile["display_name"],
        "short_name": profile["short_name"],
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "cad_bom_totals": {
            "part_count": total_parts,
            "fabricated_part_count": cat_counts["fabricated_structural"],
            "printable_part_count": cat_counts["printable_petg_pom"],
            "cots_modeled_part_count": cat_counts["cots_hardware_and_drive"],
            "soft_consumable_part_count": cat_counts["soft_contact_and_consumables"],
            "total_estimated_mass_kg": total_mass,
            "profile_estimated_mass_kg": profile_mass,
            "mass_delta_kg": round(total_mass - profile_mass, 3),
        },
        "groups": groups_out,
        "cots_fastener_schedule": [dict(x) for x in spec["cots_fastener_schedule"]],
        "electrical_parts": [dict(x) for x in spec["electrical_parts"]],
        "assembly_sequence": list(spec["assembly_sequence"]),
        "serviceability_notes": str(spec["serviceability_notes"]),
    }
    return validate_sub_bom(payload, machine_id, profile)


def validate_sub_bom(
    payload: dict[str, Any],
    expected_machine_id: str,
    profile: dict[str, Any],
) -> dict[str, Any]:
    """Validate sub-BOM schema, mass parity, non-modeled fastener isolation, and hygiene."""
    src = f"machines/{expected_machine_id}/sub-bom.json"
    if payload.get("schema") != SUB_BOM_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    if payload.get("machine_id") != expected_machine_id:
        raise SchemaValidationError(f"{src}: machine_id mismatch")
    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")

    groups = payload.get("groups")
    if not isinstance(groups, dict) or tuple(groups.keys()) != SUB_BOM_CATEGORIES:
        raise SchemaValidationError(f"{src}: groups must exactly match {SUB_BOM_CATEGORIES}")

    recomputed_parts = 0
    recomputed_mass = 0.0
    for cat in SUB_BOM_CATEGORIES:
        grp = groups[cat]
        parts = grp.get("parts")
        if not isinstance(parts, list) or not parts:
            raise SchemaValidationError(f"{src}.groups.{cat}: must have at least one part")
        g_count = 0
        g_mass = 0.0
        for p in parts:
            sp = p.get("scad_part")
            if sp not in REQUIRED_PART_NAMES:
                raise SchemaValidationError(
                    f"{src}.groups.{cat}.{p.get('name')}: invalid scad_part {sp!r} (must be in {REQUIRED_PART_NAMES})"
                )
            qty = require_strict_int(p.get("qty"), f"{src}.groups.{cat}.qty")
            if qty <= 0:
                raise SchemaValidationError(f"{src}.groups.{cat}: invalid qty {qty!r}")
            unit_m = require_finite_num(p.get("unit_mass_kg"), f"{src}.groups.{cat}.unit_mass_kg")
            line_m = require_finite_num(p.get("est_mass_kg"), f"{src}.groups.{cat}.est_mass_kg")
            if unit_m <= 0 or line_m <= 0:
                raise SchemaValidationError(f"{src}.groups.{cat}: masses must be > 0")
            if abs(round(qty * unit_m, 3) - line_m) > 0.01:
                raise SchemaValidationError(f"{src}.groups.{cat}.{p.get('name')}: line mass mismatch")
            if p.get("cad_modeled") is not True:
                raise SchemaValidationError(f"{src}.groups.{cat}.{p.get('name')}: CAD group part must have cad_modeled=true")
            g_count += qty
            g_mass += line_m
        if require_strict_int(grp.get("part_count"), f"{src}.groups.{cat}.part_count") != g_count:
            raise SchemaValidationError(f"{src}.groups.{cat}: part_count mismatch")
        grp_mass = require_finite_num(grp.get("est_mass_kg"), f"{src}.groups.{cat}.est_mass_kg")
        if abs(grp_mass - round(g_mass, 3)) > 0.01:
            raise SchemaValidationError(f"{src}.groups.{cat}: est_mass_kg mismatch")
        recomputed_parts += g_count
        recomputed_mass += round(g_mass, 3)

    totals = payload.get("cad_bom_totals", {})
    if not isinstance(totals, dict):
        raise SchemaValidationError(f"{src}: cad_bom_totals must be an object")
    expected_cat_keys = {
        "fabricated_part_count": "fabricated_structural",
        "printable_part_count": "printable_petg_pom",
        "cots_modeled_part_count": "cots_hardware_and_drive",
        "soft_consumable_part_count": "soft_contact_and_consumables",
    }
    for tkey, cat_key in expected_cat_keys.items():
        tval = totals.get(tkey)
        if isinstance(tval, bool) or not isinstance(tval, int) or tval != groups[cat_key]["part_count"]:
            raise SchemaValidationError(f"{src}: {tkey} mismatch (got {tval!r})")
    tot_parts = totals.get("part_count")
    if isinstance(tot_parts, bool) or not isinstance(tot_parts, int) or tot_parts != recomputed_parts:
        raise SchemaValidationError(f"{src}: total part_count mismatch")
    tot_mass = require_finite_num(totals.get("total_estimated_mass_kg"), f"{src}: total_estimated_mass_kg")
    profile_mass = float(profile["dimensions"]["estimated_mass_kg"])
    if abs(round(recomputed_mass, 3) - tot_mass) > 0.01:
        raise SchemaValidationError(f"{src}: total_estimated_mass_kg mismatch")
    if abs(recomputed_mass - profile_mass) > MASS_RECONCILIATION_TOLERANCE_KG:
        raise SchemaValidationError(
            f"{src}: reconciled mass {recomputed_mass:.3f} kg differs from profile "
            f"{profile_mass:.3f} kg by more than ±{MASS_RECONCILIATION_TOLERANCE_KG} kg"
        )

    fasteners = payload.get("cots_fastener_schedule")
    if not isinstance(fasteners, list) or not fasteners:
        raise SchemaValidationError(f"{src}: cots_fastener_schedule must not be empty")
    for idx, f in enumerate(fasteners):
        if f.get("cad_modeled") is not False:
            raise SchemaValidationError(
                f"{src}.cots_fastener_schedule[{idx}]: unmodeled fastener must set cad_modeled=false"
            )
        qty_est = f.get("qty_est")
        if isinstance(qty_est, bool) or not isinstance(qty_est, int) or qty_est <= 0:
            raise SchemaValidationError(f"{src}.cots_fastener_schedule[{idx}]: invalid qty_est")

    _validate_electrical_parts(payload, src, powered=bool(profile["mechanics"]["electronics_required"]))

    seq = payload.get("assembly_sequence")
    if not isinstance(seq, list) or len(seq) < 4:
        raise SchemaValidationError(f"{src}: assembly_sequence must contain >= 4 steps")

    return payload


def _validate_electrical_parts(payload: dict[str, Any], src: str, *, powered: bool) -> None:
    """Check each row, and that no part has two of them. safety_wiring and build_manual check what is missing."""
    parts = payload.get("electrical_parts")
    if not isinstance(parts, list) or bool(parts) != powered:
        raise SchemaValidationError(f"{src}: a powered machine needs electrical_parts, and a 0 W machine has none")
    cad_parts = {p["name"] for group in payload["groups"].values() for p in group["parts"]}
    seen: set[str] = set()
    for idx, row in enumerate(parts):
        where = f"{src}.electrical_parts[{idx}]"
        ids = row.get("ids")
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i for i in ids):
            raise SchemaValidationError(f"{where}: ids must name at least one part")
        if len(set(ids)) != len(ids) or seen & set(ids):
            raise SchemaValidationError(f"{where}: {part_label(ids)} is already on the list")
        seen.update(ids)
        if not isinstance(row.get("item"), str) or not row["item"].strip():
            raise SchemaValidationError(f"{where}: missing item")
        if require_strict_int(row.get("qty_est"), f"{where}.qty_est") <= 0:
            raise SchemaValidationError(f"{where}: invalid qty_est")
        if row.get("counted_in") is not None and row["counted_in"] not in cad_parts:
            raise SchemaValidationError(f"{where}: counted_in names no CAD part ({row['counted_in']!r})")
        rating = row.get("rating")
        if not isinstance(rating, dict):
            raise SchemaValidationError(f"{where}: rating must be an object")
        if "min_48v_a" in rating:
            if require_finite_num(rating["min_48v_a"], f"{where}.rating.min_48v_a") <= 0:
                raise SchemaValidationError(f"{where}: min_48v_a must be > 0")
            if "min_a" not in rating or require_finite_num(rating["min_a"], f"{where}.rating.min_a") <= 0:
                raise SchemaValidationError(f"{where}: min_48v_a must be paired with positive finite min_a")
        if "contacts_at" in rating:
            cat = rating["contacts_at"]
            contacts_a = rating.get("contacts_a")
            if not isinstance(cat, dict) or not cat or not isinstance(contacts_a, dict):
                raise SchemaValidationError(f"{where}: contacts_at must be a non-empty object paired with contacts_a")
            for k, v in cat.items():
                if k not in contacts_a or not isinstance(v, str) or not v.strip():
                    raise SchemaValidationError(
                        f"{where}: contacts_at[{k!r}] must name a contacts_a key with a non-empty voltage string"
                    )


def write_all_sub_boms(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in EXPECTED_MACHINE_IDS:
        bom = build_sub_bom(mid, profiles[mid])
        write_json_clean(root / "machines" / mid / "sub-bom.json", bom)
        out[mid] = bom
    return out


def validate_all_sub_boms(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in EXPECTED_MACHINE_IDS:
        path = root / "machines" / mid / "sub-bom.json"
        if not path.exists():
            raise SchemaValidationError(f"Missing machines/{mid}/sub-bom.json; run sub_bom")
        expected = build_sub_bom(mid, profiles[mid])
        actual = validate_sub_bom(loads_strict_json(path), mid, profiles[mid])
        if actual != expected:
            raise SchemaValidationError(
                f"machines/{mid}/sub-bom.json out of sync; run `python3 -m dog_machines.sub_bom`"
            )
        out[mid] = actual
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify reconciled D01-D06 hardware sub-BOMs.")
    parser.add_argument("--check", action="store_true", help="Verify tracked sub-bom.json parity without writing.")
    args = parser.parse_args(argv)
    if args.check:
        boms = validate_all_sub_boms()
        summary = ", ".join(
            f"{m.upper()}={boms[m]['cad_bom_totals']['total_estimated_mass_kg']:.1f}kg"
            for m in EXPECTED_MACHINE_IDS
        )
        print(f"Sub-BOM parity PASS (6/6): {summary}")
    else:
        boms = write_all_sub_boms()
        summary = ", ".join(
            f"{m.upper()}={boms[m]['cad_bom_totals']['part_count']}p/{boms[m]['cad_bom_totals']['total_estimated_mass_kg']:.1f}kg"
            for m in EXPECTED_MACHINE_IDS
        )
        print(f"Generated 6 sub-BOMs: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
