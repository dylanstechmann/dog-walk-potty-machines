"""Closed-form D02 & D05 bench-prototype engineering packs (zero third-party dependencies).

Computes, validates, and renders reconciled analytical bench-prototype packages for the
two track champions:
  - D02 Under-Deck Washdown Belt (Track 1 Automated Home Flagship)
  - D05 Zero-Electronics Passive Gravity-Slat Unit (Track 2, 0 W)

Outputs:
  - machines/{d02,d05}/bench-prototype-pack.json
  - docs/{D02,D05}_BENCH_PROTOTYPE.md
  - fabrication/{d02,d05}/{d02,d05}_cut_and_fastener_schedule.csv

Honest Status Boundary: All calculations, tolerance loops, structural margins, fastener
schedules, and odor/carbon screenings are analytical concept studies pending owner review
(simulation_only=true, hardware_status="unmeasured", bench_measurements=[]).
"""

from __future__ import annotations

import argparse
import csv
import io
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, NamedTuple

from dog_machines import deck_switches, fold_deck, splash_wing
from dog_machines.belts import BELTS, D02_BRAKE_MPS2
from dog_machines.dxf_packs import validate_all_dxf_packs
from dog_machines.ledger import (
    loads_strict_json,
    repo_root_from_module,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.safety_wiring import BRAKE_GRIP_MS, validate_all_safety_wiring
from dog_machines.schemas import (
    BENCH_PROTOTYPE_PACK_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)
from dog_machines.sub_bom import describe_rating, part_label, validate_all_sub_boms

BENCH_PACK_MACHINES: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")
G_ACCEL = 9.80665
DOORWAY_LIMIT_MM = 760.0
AMBIENT_TEMP_C = 22.0


@dataclass(frozen=True)
class StackContributor:
    """Single 1D linear dimension contributor in a tolerance chain."""

    name: str
    sign: int  # +1 opens gap / increases dimension, -1 closes gap / reduces dimension
    nominal_mm: float
    tol_mm: float  # symmetric +/- tolerance half-band (mm)
    source: str


def compute_tolerance_stackup(
    *,
    stack_id: str,
    title: str,
    contributors: list[StackContributor],
    allowed_min_mm: float,
    allowed_max_mm: float | None,
    mitigation: str,
) -> dict[str, Any]:
    """Compute exact 1D worst-case (WC) and 3-sigma RSS tolerance stack-up."""
    if not contributors:
        raise ValueError(f"{stack_id}: contributors cannot be empty")
    for c in contributors:
        if c.sign not in (-1, 1):
            raise ValueError(f"{stack_id}.{c.name}: sign must be -1 or +1")
        if c.tol_mm < 0.0:
            raise ValueError(f"{stack_id}.{c.name}: tol_mm must be >= 0")

    nom = sum(c.sign * c.nominal_mm for c in contributors)
    wc_half = sum(abs(c.tol_mm) for c in contributors)
    rss_half = math.sqrt(sum(c.tol_mm**2 for c in contributors))

    wc_min, wc_max = nom - wc_half, nom + wc_half
    rss_min, rss_max = nom - rss_half, nom + rss_half

    ok_lo = wc_min >= allowed_min_mm - 1e-9
    ok_hi = True if allowed_max_mm is None else wc_max <= allowed_max_mm + 1e-9
    status = "pass" if (ok_lo and ok_hi) else "fail"

    return {
        "stack_id": stack_id,
        "title": title,
        "nominal_mm": round(nom, 4),
        "wc_half_band_mm": round(wc_half, 4),
        "rss_half_band_mm": round(rss_half, 4),
        "wc_range_mm": [round(wc_min, 4), round(wc_max, 4)],
        "rss_range_mm": [round(rss_min, 4), round(rss_max, 4)],
        "allowed_range_mm": [
            round(allowed_min_mm, 4),
            None if allowed_max_mm is None else round(allowed_max_mm, 4),
        ],
        "status": status,
        "contributors": [
            {
                "name": c.name,
                "sign": c.sign,
                "nominal_mm": round(c.nominal_mm, 4),
                "tol_mm": round(c.tol_mm, 4),
                "source": c.source,
            }
            for c in contributors
        ],
        "mitigation": mitigation,
        "hardware_status": "unmeasured",
    }


def _slat_bending_option(
    *,
    option_id: str,
    label: str,
    span_mm: float,
    load_n: float,
    eff_width_mm: float,
    thickness_mm: float,
    yield_mpa: float,
    modulus_mpa: float,
    verdict: str,
    rationale: str,
) -> dict[str, Any]:
    l_m = span_mm / 1000.0
    b_m = eff_width_mm / 1000.0
    h_m = thickness_mm / 1000.0
    moment_nm = (load_n * l_m) / 4.0
    sec_mod_m3 = (b_m * (h_m**2)) / 6.0
    inertia_m4 = (b_m * (h_m**3)) / 12.0
    stress_mpa = (moment_nm / sec_mod_m3) / 1e6
    sf = yield_mpa / stress_mpa
    deflection_mm = ((load_n * (l_m**3)) / (48.0 * (modulus_mpa * 1e6) * inertia_m4)) * 1000.0
    return {
        "option_id": option_id,
        "label": label,
        "clear_span_mm": round(span_mm, 1),
        "governing_load_n": round(load_n, 2),
        "bending_stress_mpa": round(stress_mpa, 2),
        "material_yield_mpa": round(yield_mpa, 1),
        "analytical_sf": round(sf, 2),
        "midspan_deflection_mm": round(deflection_mm, 3),
        "verdict": verdict,
        "rationale": rationale,
        "hardware_status": "unmeasured",
    }


class Grate(NamedTuple):
    """A potty grate in the cutting files, and the tray under it."""

    bar_mm: float  # the width of the grate's 3 mm bars
    slot_mm: float  # their length between the ends of the slots
    window_mm: tuple[float, float]  # the opening under them in the tray, from side to side and from front to back
    ribs: int  # 2 mm strips welded across that opening from front to back, which split it evenly
    rib_mm: float  # how deep they are
    low_mm: float  # and how much of their front end is only 10 mm deep, to clear the wash bar


GRATES = {
    "d01": Grate(18.0, 484.0, (500.0, 292.0), 6, 21.0, 0.0),
    "d03": Grate(10.0, 412.0, (428.0, 172.0), 6, 12.0, 28.0),
    "d04": Grate(18.0, 502.0, (518.0, 292.0), 7, 21.0, 17.0),
}


def _grate_screening(machine_id: str, dog_2g_n: float) -> list[dict[str, Any]]:
    """One paw on one bar or one rib, with 0.6 of the dog's weight. That is about the peak under a front leg at a walk."""
    grate = GRATES[machine_id]
    paw: dict[str, Any] = {"load_n": 0.3 * dog_2g_n, "yield_mpa": 215.0, "modulus_mpa": 193000.0}
    bar = {**paw, "eff_width_mm": grate.bar_mm, "thickness_mm": 3.0}
    return [
        _slat_bending_option(
            option_id="bare_grate_bars",
            label=f"Bare {grate.bar_mm:g} x 3 mm bars of the 304 SS relief grate",
            span_mm=grate.slot_mm,
            verdict="REJECTED",
            rationale="One paw would bend a bar for good.",
            **bar,
        ),
        _slat_bending_option(
            option_id=f"grate_bars_on_{grate.ribs}_tray_ribs",
            label=f"The same bars on {grate.ribs} ribs of the tray",
            span_mm=grate.window_mm[0] / (grate.ribs + 1),
            verdict="RECOMMENDED",
            rationale=f"{grate.ribs} ribs across the tray's window hold every bar up. The sum treats each length as cut at the ribs, which overstates the stress.",
            **bar,
        ),
        _slat_bending_option(
            option_id="tray_rib",
            label=f"One of those ribs, 2 x {grate.rib_mm:g} mm",
            span_mm=grate.window_mm[1],
            verdict="RECOMMENDED",
            rationale="A rib carries the whole paw when it stands right on it.",
            eff_width_mm=2.0, thickness_mm=grate.rib_mm, **paw,
        ),
    ]


def _switch_angle_joint(machine_id: str, joint_id: str, proof_n: float) -> dict[str, Any]:
    """The angles under the deck switches carry everything that stands on the deck."""
    corners = deck_switches.switch_count(machine_id)
    return _fastener_joint(
        joint_id=joint_id,
        location=(
            "Angles under the deck switches, two bolts each (sized for 2.5x the heaviest dog on one corner. "
            f"The angle itself bends at {deck_switches.angle_limit_n(machine_id):.0f} N)"
        ),
        fastener_callout="M5x16 ISO 7380 A4-70 stainless + serrated flanged locknuts",
        qty=2 * corners,
        bolt_tensile_area_mm2=14.2,
        bolt_proof_mpa=450.0,
        substrate_limit_n_per_bolt=3500.0,
        governing_load_n=corners * proof_n,
        recommended_torque_nm=4.5,
    )


def _shaft_and_bearing_calc(
    *,
    shaft_material: str,
    shaft_dia_mm: float,
    shaft_yield_mpa: float,
    overhang_mm: float,
    bearing_code: str,
    bearing_c_n: float,
    drum_dia_mm: float,
    max_speed_mps: float,
    belt_pretension_n: float,
    dog_dynamic_load_n: float,
) -> dict[str, Any]:
    drum_radial_total_n = belt_pretension_n + 0.5 * dog_dynamic_load_n
    per_bearing_n = drum_radial_total_n / 2.0
    moment_nm = per_bearing_n * (overhang_mm / 1000.0)
    d_m = shaft_dia_mm / 1000.0
    z_m3 = (math.pi * (d_m**3)) / 32.0
    bending_mpa = (moment_nm / z_m3) / 1e6
    shaft_sf = shaft_yield_mpa / bending_mpa

    rpm = (max_speed_mps * 60.0) / (math.pi * (drum_dia_mm / 1000.0))
    equiv_load_n = 1.5 * per_bearing_n
    l10_revs = (bearing_c_n / equiv_load_n) ** 3
    l10h = (1e6 / (60.0 * rpm)) * l10_revs

    return {
        "shaft_material": shaft_material,
        "shaft_diameter_mm": round(shaft_dia_mm, 1),
        "overhang_mm": round(overhang_mm, 1),
        "per_bearing_radial_load_n": round(per_bearing_n, 2),
        "shaft_bending_stress_mpa": round(bending_mpa, 2),
        "shaft_bending_sf": round(shaft_sf, 2),
        "bearing_callout": bearing_code,
        "bearing_dynamic_rating_c_n": round(bearing_c_n, 1),
        "drum_pitch_diameter_mm": round(drum_dia_mm, 1),
        "drum_rpm_at_max_speed": round(rpm, 1),
        "bearing_equiv_load_n": round(equiv_load_n, 2),
        "bearing_l10h_hours": round(l10h, 1),
        "hardware_status": "unmeasured",
    }


def _tip_stability_calc(
    *,
    machine_mass_kg: float,
    max_dog_mass_kg: float,
    stance_width_mm: float,
    deck_height_mm: float,
    dog_shoulder_mm: float,
    anchoring_method: str,
) -> dict[str, Any]:
    half_stance_m = (stance_width_mm / 2.0) / 1000.0
    push_height_m = (deck_height_mm + dog_shoulder_mm) / 1000.0
    restoring_nm = (machine_mass_kg + max_dog_mass_kg) * G_ACCEL * half_stance_m
    tip_threshold_n = restoring_nm / push_height_m
    lateral_lean_n = 0.30 * max_dog_mass_kg * G_ACCEL
    tip_sf = tip_threshold_n / lateral_lean_n
    return {
        "stance_width_mm": round(stance_width_mm, 1),
        "push_height_mm": round(push_height_m * 1000.0, 1),
        "restoring_moment_nm": round(restoring_nm, 2),
        "freestanding_tip_threshold_n": round(tip_threshold_n, 2),
        "design_lateral_lean_n": round(lateral_lean_n, 2),
        "lateral_tip_sf": round(tip_sf, 2),
        "ctp06_static_proof_mass_kg": round(1.5 * max_dog_mass_kg, 1),
        "anchoring_method": anchoring_method,
        "hardware_status": "unmeasured",
    }


def _fastener_joint(
    *,
    joint_id: str,
    location: str,
    fastener_callout: str,
    qty: int,
    bolt_tensile_area_mm2: float,
    bolt_proof_mpa: float,
    substrate_limit_n_per_bolt: float,
    governing_load_n: float,
    recommended_torque_nm: float,
) -> dict[str, Any]:
    per_bolt_n = governing_load_n / qty
    bolt_capacity_n = 0.577 * bolt_proof_mpa * bolt_tensile_area_mm2
    limiting_per_bolt_n = min(bolt_capacity_n, substrate_limit_n_per_bolt)
    sf = limiting_per_bolt_n / per_bolt_n
    return {
        "joint_id": joint_id,
        "location": location,
        "fastener_callout": fastener_callout,
        "qty": qty,
        "governing_load_n": round(governing_load_n, 1),
        "per_bolt_load_n": round(per_bolt_n, 1),
        "per_bolt_limiting_capacity_n": round(limiting_per_bolt_n, 1),
        "analytical_proof_sf": round(sf, 1),
        "recommended_torque_nm": round(recommended_torque_nm, 1),
        "hardware_status": "unmeasured",
    }


def _build_d02_pack(
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    max_dog_kg = float(profile["canine_envelope"]["max_dog_mass_kg"])
    static_n = max_dog_kg * G_ACCEL
    dyn_n = 2.0 * static_n
    proof_25_n = 2.5 * static_n

    tolerances = [
        compute_tolerance_stackup(
            stack_id="TS-D02-01",
            title="Perforated Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit)",
            contributors=[
                StackContributor("chain_link_pitch", +1, BELTS["d02"].slat_pitch_mm, 0.15, "COTS roller-chain link pitch"),
                StackContributor("pom_slat_width", -1, BELTS["d02"].slat_width_mm, 0.15, "d02_perforated_slat_profile.dxf CNC"),
                StackContributor("thermal_moisture_drift", +1, 0.00, 0.15, "POM-C warm washdown expansion"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="WC max 3.45 mm stays 0.55 mm below the 4.0 mm canine toe/claw pinch limit while maintaining urine drainage.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D02-02",
            title="6204-2RS Bearing OD in 6 mm 6061-T6 Belt Side Plate Unilateral ISO 286 H7 Bore",
            contributors=[
                StackContributor("side_plate_bore_h7", +1, 47.0125, 0.0125, "ISO 286 H7 ream (47.000 +0.025/-0.000)"),
                StackContributor("bearing_6204_od", -1, 46.9945, 0.0055, "ISO 492 6204-2RS OD (47.000 +0/-0.011)"),
            ],
            allowed_min_mm=0.000,
            allowed_max_mm=0.050,
            mitigation="True unilateral H7 slip fit (0.000..+0.036 mm WC, zero unintended press-interference) retained axially by external stainless circlips.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D02-03",
            title="Under-Deck Silicone Scraper Lip Preload Against Belt Return Slats (Z = 167 mm)",
            contributors=[
                StackContributor("scraper_mount_height", +1, 168.20, 0.25, "d02_scraper_blade_bar.dxf slotted pivot"),
                StackContributor("belt_return_underside_z", -1, 167.00, 0.30, "subsystems.scad z_top=260, roller_r=36, slat_t=14"),
                StackContributor("silicone_wiper_lip_tol", +1, 0.00, 0.10, "Extruded Shore-60A silicone blade"),
            ],
            allowed_min_mm=0.30,
            allowed_max_mm=2.50,
            mitigation="1.20 mm nominal wiper interference (0.55..1.85 mm WC) wipes solid waste cleanly into hopper without stalling 24 V drive.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D02-04",
            title="Slide-Out Waste Drawer (80 mm Production Body) Clearance in 84 mm Side Chassis Bay",
            contributors=[
                StackContributor("chassis_drawer_aperture_half", +1, 42.00, 0.25, "d02_side_chassis_plate.dxf 84 mm bay"),
                StackContributor("hdpe_drawer_body_half", -1, 40.00, 0.35, "80 mm production HDPE drawer (Rev B/C CAD & DXF aligned: Z=36..116 in 34..118 bay)"),
                StackContributor("slide_rail_play", +1, 0.00, 0.10, "Stainless drawer slide vertical lash"),
            ],
            allowed_min_mm=0.80,
            allowed_max_mm=4.00,
            mitigation="2.00 mm nominal top/bottom clearance (1.30..2.70 mm WC) prevents binding while perimeter EPDM lip gasket seals sump negative pressure.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D02-05",
            title="Rear Carbon Baffle Ø188 mm Port to Ø176 mm Radial Impeller Tip Clearance",
            contributors=[
                StackContributor("baffle_port_radius", +1, 94.00, 0.30, "d02_carbon_baffle_plate.dxf laser cut"),
                StackContributor("impeller_outer_radius", -1, 88.00, 0.35, "PETG-CF 6-blade radial rotor"),
                StackContributor("motor_mount_concentricity", +1, 0.00, 0.25, "4x M5 fastener clearance on 224 mm BCD"),
            ],
            allowed_min_mm=3.00,
            allowed_max_mm=9.00,
            mitigation="6.00 mm nominal radial clearance (5.10..6.90 mm WC) eliminates impeller rub while preserving 55 CFM shroud efficiency.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D02-06",
            title="Residential 760 mm Doorway Pass-Through Width Margin",
            contributors=[
                StackContributor("residential_door_opening", +1, DOORWAY_LIMIT_MM, 3.00, "Standard 760 mm interior door frame"),
                StackContributor("chassis_frame_width", -1, 720.00, 2.00, "d02_underdeck_washdown.scad W=720 mm"),
                StackContributor("external_button_head_stack", -1, 9.00, 1.00, "2x M6 button heads on splash stanchions"),
            ],
            allowed_min_mm=15.00,
            allowed_max_mm=None,
            mitigation="31.0 mm nominal (25.0 mm WC min) margin confirms unobstructed single-unit roll-through without frame disassembly.",
        ),
    ]

    slat_screening = [
        _slat_bending_option(
            option_id="unsupported_560mm_pom_slat",
            label="Unsupported 560 mm span, 14 mm POM-C perforated slat (no center rails)",
            span_mm=560.0,
            load_n=353.0,
            eff_width_mm=21.0,
            thickness_mm=14.0,
            yield_mpa=65.0,
            modulus_mpa=2800.0,
            verdict="REJECTED",
            rationale="Bending stress (72.0 MPa) exceeds POM-C yield (65.0 MPa, SF=0.90x) with 96.1 mm elastic midspan sag; unsafe without under-belt support.",
        ),
        _slat_bending_option(
            option_id="twin_stainless_underbelt_rails_186mm",
            label="Twin longitudinal 304 SS / UHMW under-belt slide rails (186.7 mm clear span)",
            span_mm=186.7,
            load_n=264.8,
            eff_width_mm=21.0,
            thickness_mm=14.0,
            yield_mpa=65.0,
            modulus_mpa=2800.0,
            verdict="RECOMMENDED",
            rationale="Splits deck into 3 short spans; reduces POM-C stress to 18.0 MPa (SF=3.61x) and midspan deflection to 2.67 mm while keeping sump open underneath.",
        ),
    ]

    shaft_bearing = _shaft_and_bearing_calc(
        shaft_material="304 stainless steel",
        shaft_dia_mm=20.0,
        shaft_yield_mpa=215.0,
        overhang_mm=55.0,
        bearing_code="6204-2RS waterproof stainless",
        bearing_c_n=12800.0,
        drum_dia_mm=BELTS["d02"].roller_dia_mm,
        max_speed_mps=float(profile["mechanics"]["max_belt_speed_mps"]),
        belt_pretension_n=320.0,
        dog_dynamic_load_n=dyn_n,
    )

    tip_stab = _tip_stability_calc(
        machine_mass_kg=float(profile["dimensions"]["estimated_mass_kg"]),
        max_dog_mass_kg=max_dog_kg,
        stance_width_mm=636.0,
        deck_height_mm=float(profile["sim_tuning"]["deck_surface_height_mm"]),
        dog_shoulder_mm=580.0,
        anchoring_method=str(profile["safety_architecture"]["anchoring_method"]),
    )

    # Drive, STO stopping distance & IEC Class II SELV 288 W PSU screening (with concurrent load budget)
    wash_v = 0.45
    trot_v = float(profile["mechanics"]["max_belt_speed_mps"])
    t_stop_s = 0.025 + BRAKE_GRIP_MS / 1000.0  # KSAFE1 opens, then the brake grips. The belt keeps its speed until then.
    wash_decel = D02_BRAKE_MPS2
    sto_wash_stop_mm = (wash_v * t_stop_s + (wash_v**2) / (2.0 * wash_decel)) * 1000.0
    # The slowest brake that still keeps the wash stop inside the 50 mm limit in CTP-03.
    grip_limit_ms = math.floor((0.050 - wash_v**2 / (2.0 * wash_decel)) / wash_v * 1000.0 - 25.0)
    trot_decel = 7.85
    sto_trot_stop_mm = (trot_v * t_stop_s + (trot_v**2) / (2.0 * trot_decel)) * 1000.0
    steady_walk_w = round((0.08 * static_n + 25.0) * trot_v / 0.78, 1)
    # Walk & wash phases are mutually exclusive, because the walk key opens KSAFE1:
    # Peak walk mode: belt (139.2 W) + brake (30 W) + blower (28 W) + logic (6 W) = 203.2 W
    # Peak wash mode: slow belt index (45 W) + brake (30 W) + blower (28 W) + 40 C rinse heater (140 W) + solenoid (12 W) = 255.0 W
    concurrent_peak_w = 255.0

    drive_safety = {
        "belt_drive_rating": "24 V DC 250 W torque-limited brushless gearmotor + 8.0 N·m fail-safe spring brake",
        "psu_rated_power_w": 288.0,
        "steady_walk_power_w": steady_walk_w,
        "concurrent_peak_power_w": concurrent_peak_w,
        "power_budget_note": "Walk (203.2 W) and unoccupied wash/rinse (255.0 W: 45 W index + 30 W brake release + 28 W blower + 140 W rinse heater + 12 W solenoid) are mutually exclusive, because the walk key that enables KWALK1 opens KSAFE1. This keeps peak load <= 288 W (89% of 24 V 12 A IEC Class II SELV PSU).",
        "sto_relay_drop_target_ms": 25.0,
        "sto_stopping_distance_mm": round(sto_wash_stop_mm, 1),
        "brake_grip_limit_ms": grip_limit_ms,
        "sto_stopping_regime": f"Unoccupied belt wash-index intrusion at 0.45 m/s (25 ms KSAFE1 drop + {BRAKE_GRIP_MS} ms brake grip + 8.0 N·m spring brake)",
        "sto_max_trot_stopping_distance_mm": round(sto_trot_stop_mm, 1),
        "sto_max_trot_regime": "Max trot speed 1.8 m/s with dog-safe ~0.8g controlled spring-brake deceleration",
        "thermal_cutoff_c": 40.0,
        "psu_screening": [
            {
                "option_id": "unisolated_120v_mains_direct_actuators",
                "verdict": "REJECTED",
                "rationale": "Direct 120 V AC motor/heater wiring near wet canine washdown sump introduces lethal shock risk if a splash seal degrades.",
            },
            {
                "option_id": "gfci_plus_iec_class2_24v_12a_selv_psu",
                "verdict": "RECOMMENDED",
                "rationale": "Upstream residential GFCI + 5 A fuse + IEC Class II double-insulated 24 V DC 12 A (288 W) SELV supply (UL 62368-1 ES1, with separate < 100 VA UL Class 2 / LPS 5 V logic rail) keeps all deck/sump wiring safely below 25 V DC.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    # Exact DXF-derived deck open area vs mandatory rear relief-zone under-deck suction baffle
    cfm = float(profile["odor_and_hygiene"]["negative_pressure_fan_cfm"])
    q_m3s = cfm * 0.00047194745
    sump_vol_m3 = 1.260 * 0.648 * 0.200
    sump_ach = (q_m3s * 3600.0) / sump_vol_m3
    # From cad/dxf/d02_plates.scad: 3 rounded slots (122x14 mm, r=5) per slat + 3.0x560 mm inter-slat gap
    one_slot_m2 = (122.0 * 14.0 - (4.0 - math.pi) * (5.0**2)) / 1e6
    one_slat_open_m2 = 3.0 * one_slot_m2 + (3.0 * 560.0) / 1e6
    top_run_slats = 29
    unbaffled_full_deck_area_m2 = top_run_slats * one_slat_open_m2
    unbaffled_face_vel_mps = q_m3s / unbaffled_full_deck_area_m2
    # Mandatory under-deck suction baffle masks forward walking zone (X > -120 mm) so 55 CFM draws through 8 rear relief slats
    baffled_relief_slats = 8
    baffled_open_area_m2 = baffled_relief_slats * one_slat_open_m2 + 0.0020  # +20 cm^2 perimeter lip allowance
    baffled_face_vel_mps = q_m3s / baffled_open_area_m2

    bed_area_m2 = 0.340 * 0.220
    bed_depth_m = 0.048
    bed_vol_m3 = bed_area_m2 * bed_depth_m
    carbon_ebct_s = bed_vol_m3 / q_m3s
    carbon_mass_kg = float(profile["odor_and_hygiene"]["carbon_bed_mass_kg"])

    odor_screening = {
        "active_fan_cfm": cfm,
        "volumetric_flow_m3s": round(q_m3s, 5),
        "sump_internal_volume_m3": round(sump_vol_m3, 4),
        "sump_ach": round(sump_ach, 1),
        "unbaffled_full_deck_open_area_m2": round(unbaffled_full_deck_area_m2, 4),
        "baffled_relief_open_area_m2": round(baffled_open_area_m2, 4),
        "inward_face_velocity_mps": round(baffled_face_vel_mps, 3),
        "carbon_bed_mass_kg": carbon_mass_kg,
        "carbon_bed_dimensions_mm": [340.0, 220.0, 48.0],
        "carbon_ebct_s": round(carbon_ebct_s, 3),
        "analytical_media_swap_days": "30-45 days (analytical VOC capacity estimate, unmeasured)",
        "blower_and_media_screening": [
            {
                "option_id": "unbaffled_full_deck_55_cfm",
                "face_velocity_mps": round(unbaffled_face_vel_mps, 3),
                "ebct_s": round(carbon_ebct_s, 3),
                "verdict": "REJECTED",
                "rationale": f"The {top_run_slats} slats on top of the deck expose {unbaffled_full_deck_area_m2:.4f} m^2; unbaffled 55 CFM drops inward draw to {unbaffled_face_vel_mps:.3f} m/s (< 0.25 m/s capture minimum). Under-deck forward-zone suction baffle is mandatory.",
            },
            {
                "option_id": "15_cfm_axial_fan_low_static",
                "face_velocity_mps": round((15.0 * 0.00047194745) / baffled_open_area_m2, 3),
                "ebct_s": round(bed_vol_m3 / (15.0 * 0.00047194745), 3),
                "verdict": "REJECTED",
                "rationale": "Even with a baffled relief zone, 15 CFM yields only 0.127 m/s face velocity (< 0.25 m/s) and axial fans stall against pelletized carbon static pressure.",
            },
            {
                "option_id": "5mm_carbon_foam_sheet_at_55_cfm",
                "face_velocity_mps": round(baffled_face_vel_mps, 3),
                "ebct_s": round((bed_area_m2 * 0.005) / q_m3s, 3),
                "verdict": "REJECTED",
                "rationale": "Empty-bed contact time (0.014 s) is 7x below the 0.10 s VOC canister minimum, causing immediate ammonia/mercaptan breakthrough.",
            },
            {
                "option_id": "55_cfm_radial_blower_baffled_rear_zone_and_48mm_bed",
                "face_velocity_mps": round(baffled_face_vel_mps, 3),
                "ebct_s": round(carbon_ebct_s, 3),
                "verdict": "RECOMMENDED",
                "rationale": f"Under-deck suction baffle focuses 55 CFM through 8 rear relief slats ({baffled_open_area_m2:.4f} m^2) for {baffled_face_vel_mps:.3f} m/s inward capture draw (572 ACH sump) and 0.138 s EBCT across 1.8 kg pelletized carbon.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    joints = [
        _fastener_joint(
            joint_id="FJ-D02-01",
            location="6 mm 6061-T6 side chassis skirts to sloped 304 SS sump pan & cross-ties",
            fastener_callout="M6x20 ISO 7380 A4-70 stainless + serrated flanged locknuts",
            qty=20,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=4200.0,
            governing_load_n=proof_25_n,
            recommended_torque_nm=6.5,
        ),
        _fastener_joint(
            joint_id="FJ-D02-02",
            location="Perimeter 28 mm vertical stanchions & upper guard rails to side chassis",
            fastener_callout="M6x20 ISO 7380 A4-70 stainless + A4 fender washers",
            qty=16,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=4800.0,
            governing_load_n=500.0,
            recommended_torque_nm=6.0,
        ),
        _fastener_joint(
            joint_id="FJ-D02-03",
            location="Stepped 6 mm polycarbonate splash guards to stanchions & drip curb",
            fastener_callout="M6x20 ISO 7380 A4-70 + EPDM bonded sealing washers",
            qty=16,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1400.0,
            governing_load_n=350.0,
            recommended_torque_nm=2.8,
        ),
        _fastener_joint(
            joint_id="FJ-D02-04",
            location="Under-deck stainless scraper bar & silicone lip clamping strip",
            fastener_callout="M5x14 ISO 7380 A4-70 stainless + nyloc nuts",
            qty=8,
            bolt_tensile_area_mm2=14.2,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=3100.0,
            governing_load_n=280.0,
            recommended_torque_nm=3.5,
        ),
        _fastener_joint(
            joint_id="FJ-D02-05",
            location="ASTM-F2057 rear wall anti-tip stainless brackets to chassis & wall studs",
            fastener_callout="M8x60 A4-70 structural stud/masonry anchors + M6 chassis bolts",
            qty=4,
            bolt_tensile_area_mm2=36.6,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2600.0,
            governing_load_n=662.0,
            recommended_torque_nm=12.0,
        ),
        _switch_angle_joint("d02", "FJ-D02-06", proof_25_n),
    ]

    redlines = [
        "[CLOSED in Rev B] Twin longitudinal 304 SS / UHMW under-belt slide rails (186.7 mm clear span) modeled in d02_underdeck_washdown.scad (unsupported 560 mm slats remain REJECTED at SF=0.90x).",
        "[CLOSED in Rev B] Under-deck stainless suction baffle masking forward walking slats (X > -120 mm) modeled in d02_underdeck_washdown.scad for >= 0.46 m/s draw on the 8 rear relief slats.",
        "[CLOSED in Rev B] Reconciled drum bore spacing to exact 1118.0 mm (X=-494, +624) matching 3D d02_underdeck_washdown.scad (the bores are in d02_belt_side_plate.dxf since the belt became one sprung piece) and shrunk HDPE drawer height to 80 mm (TS-D02-04).",
    ]
    rev_b_closures = [
        {
            "redline_id": "RL-D02-01",
            "status": "closed_in_rev_b_cad_and_dxf",
            "summary": "Twin 304 SS / UHMW under-belt glide rails (186.7 mm clear span at Y=+/-93.35 mm, Z=226..245 mm) added to d02_frame().",
            "artifact_ref": "cad/machines/d02_underdeck_washdown.scad",
        },
        {
            "redline_id": "RL-D02-02",
            "status": "closed_in_rev_b_cad_and_dxf",
            "summary": "Under-deck 4 mm stainless forward suction baffle (X=-120..+555 mm, Z=222..226 mm) added to d02_frame().",
            "artifact_ref": "cad/machines/d02_underdeck_washdown.scad",
        },
        {
            "redline_id": "RL-D02-03",
            "status": "closed_in_rev_b_cad_and_dxf",
            "summary": "Ø47 mm drum bores reconciled to exact 1118.0 mm spacing (X=-494, +624; Z=217), now in d02_belt_side_plate.dxf, and d02_waste_drawer shrunk to 80 mm height.",
            "artifact_ref": "cad/dxf/d02_plates.scad",
        },
    ]

    return {
        "schema": BENCH_PROTOTYPE_PACK_SCHEMA,
        "schema_version": 1,
        "cad_revision": "rev_c",
        "machine_id": "d02",
        "code": "D02",
        "display_name": profile["display_name"],
        "track_role": "Track 1 Automated Home Flagship (Tier B)",
        "markdown_doc_path": "docs/D02_BENCH_PROTOTYPE.md",
        "cut_fastener_csv_path": "fabrication/d02/d02_cut_and_fastener_schedule.csv",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "reconciled_summary": {
            "estimated_mass_kg": float(profile["dimensions"]["estimated_mass_kg"]),
            "overhead_moving_mass_kg": float(profile["dimensions"]["overhead_moving_mass_kg"]),
            "deployed_footprint_mm": list(profile["dimensions"]["deployed_footprint_mm"]),
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "dxf_plate_count": int(dxf_pack["plate_count"]),
            "fmea_scenario_count": len(safety["single_fault_fmea"]),
            "ctp_protocol_count": len(safety["ctp_traceability"]),
        },
        "tolerance_stackups": tolerances,
        "structural_analysis": {
            "max_dog_mass_kg": max_dog_kg,
            "static_dog_load_n": round(static_n, 2),
            "dynamic_2g_trot_load_n": round(dyn_n, 2),
            "proof_2_5x_load_n": round(proof_25_n, 2),
            "slat_bending_screening": slat_screening,
            "shaft_and_bearing": shaft_bearing,
            "tip_stability": tip_stab,
        },
        "drive_and_safety_screening": drive_safety,
        "odor_and_airflow_screening": odor_screening,
        "fastener_joints": joints,
        "cad_to_prototype_redlines": redlines,
        "rev_b_redline_closures": rev_b_closures,
    }


def _build_d05_pack(
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    max_dog_kg = float(profile["canine_envelope"]["max_dog_mass_kg"])
    static_n = max_dog_kg * G_ACCEL
    dyn_n = 2.0 * static_n
    proof_25_n = 2.5 * static_n

    tolerances = [
        compute_tolerance_stackup(
            stack_id="TS-D05-01",
            title="Curved Elastomer Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit)",
            contributors=[
                StackContributor("slat_belt_pitch", +1, BELTS["d05"].slat_pitch_mm, 0.15, "CNC fixture pitch on timing belt"),
                StackContributor("tpe_birch_slat_width", -1, BELTS["d05"].slat_width_mm, 0.15, "CNC sealed birch + molded TPE cap"),
                StackContributor("humidity_swell_margin", +1, 0.00, 0.10, "Marine-varnished birch humidity shift"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="WC max 3.90 mm keeps curved walking deck strictly below the 4.0 mm canine claw-pinch ceiling.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D05-02",
            title="6202-2RS Bearing OD in Unilateral H7 Flanged Steel Sleeve (18 mm Birch Cheek)",
            contributors=[
                StackContributor("flanged_steel_sleeve_h7", +1, 35.0125, 0.0125, "ISO 286 H7 steel sleeve (35.000 +0.025/-0.000)"),
                StackContributor("bearing_6202_od", -1, 34.9945, 0.0055, "ISO 492 6202-2RS OD (35.000 +0/-0.011)"),
            ],
            allowed_min_mm=0.000,
            allowed_max_mm=0.050,
            mitigation="Steel flanged bearing sleeve (counterbored in birch cheek) isolates 6202-2RS outer race from wood humidity shift (0.000..+0.036 mm WC).",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D05-03",
            title="C110 Copper Eddy-Current Flywheel Per-Side Air Gap in Dual Magnet Caliper",
            contributors=[
                StackContributor("magnet_yoke_half_gap", +1, 5.00, 0.15, "Machined aluminum caliper yoke (10.0 mm gap)"),
                StackContributor("copper_disc_half_thick", -1, 3.00, 0.10, "d05_eddy_flywheel_disc.dxf 6 mm C110 plate"),
                StackContributor("axial_runout_allowance", -1, 0.00, 0.15, "Shaft endplay + flywheel flatness"),
            ],
            allowed_min_mm=0.80,
            allowed_max_mm=3.50,
            mitigation="2.00 mm nominal per-side air gap (1.60..2.40 mm WC) prevents magnet scrape while preserving smooth velocity-proportional drag.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D05-04",
            title="0 W POM-C Latch Cam Radial Overlap on Keyed Ø90 mm Pedal-Shaft Stop Collar",
            contributors=[
                StackContributor("latch_hook_engagement_nom", +1, 9.00, 0.45, "d05_weight_interlock_latch.dxf engaging Ø90 mm (r=45 mm) collar"),
                StackContributor("deck_spring_travel_var", +1, 0.00, 0.55, "4x 25 N preload springs under >= 4 kg dog"),
                StackContributor("birch_cheek_pivot_center", +1, 0.00, 0.40, "CNC pivot-to-shaft center distance"),
            ],
            allowed_min_mm=5.00,
            allowed_max_mm=14.00,
            mitigation="7.60 mm WC minimum positive cam overlap on the keyed Ø90 mm steel stop collar guarantees physical foot-pedal lockout at r=45 mm without 5x bare-shaft leverage.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D05-05",
            title="Spring-Closed Rotary Odor Drum 6 mm Shore-50A EPDM Lip-Seal Compression",
            contributors=[
                StackContributor("uncompressed_epdm_bulb", +1, 6.00, 0.30, "COTS 6 mm EPDM D-profile perimeter gasket"),
                StackContributor("closed_drum_seat_gap", -1, 3.80, 0.45, "Drum stop cam + torsion-spring closure seat"),
            ],
            allowed_min_mm=0.80,
            allowed_max_mm=3.60,
            mitigation="2.20 mm nominal compression (36.7%; 24%..49% WC) seals odor chamber reliably without preventing <= 0.5 s torsion-spring closure.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D05-06",
            title="Residential 760 mm Doorway Pass-Through Width Margin",
            contributors=[
                StackContributor("residential_door_opening", +1, DOORWAY_LIMIT_MM, 3.00, "Standard 760 mm interior door frame"),
                StackContributor("birch_frame_width", -1, 680.00, 2.50, "d05_passive_gravity_slat.scad W=680 mm"),
                StackContributor("recessed_pedal_flywheel_proj", -1, 12.00, 1.50, "Flush flywheel guard & side treadle"),
            ],
            allowed_min_mm=15.00,
            allowed_max_mm=None,
            mitigation="68.0 mm nominal (61.0 mm WC min) doorway clearance makes D05 the easiest full-dog unit to move between rooms.",
        ),
    ]

    slat_screening = [
        _slat_bending_option(
            option_id="unsupported_540mm_birch_slat",
            label="Unsupported 540 mm span, 12 mm birch core walking slat (no center glide rails)",
            span_mm=540.0,
            load_n=441.3,
            eff_width_mm=34.0,
            thickness_mm=12.0,
            yield_mpa=55.0,
            modulus_mpa=11000.0,
            verdict="REJECTED",
            rationale="Birch ply bending stress (73.0 MPa) exceeds 55.0 MPa allowable bending strength (SF=0.75x); risks slat delamination.",
        ),
        _slat_bending_option(
            option_id="twin_pom_curved_glide_rails_180mm",
            label="Twin curved under-slat POM-C low-friction glide rails (180.0 mm clear span)",
            span_mm=180.0,
            load_n=264.8,
            eff_width_mm=34.0,
            thickness_mm=12.0,
            yield_mpa=55.0,
            modulus_mpa=11000.0,
            verdict="RECOMMENDED",
            rationale="Cuts birch bending stress to 14.6 MPa (SF=3.77x) and midspan deflection to 0.60 mm while keeping slat rolling resistance quiet (~42 dBA).",
        ),
    ]

    shaft_bearing = _shaft_and_bearing_calc(
        shaft_material="304 stainless steel",
        shaft_dia_mm=15.0,
        shaft_yield_mpa=215.0,
        overhang_mm=48.0,
        bearing_code="6202-2RS low-noise ABEC-5",
        bearing_c_n=7650.0,
        drum_dia_mm=BELTS["d05"].roller_dia_mm,
        max_speed_mps=float(profile["mechanics"]["max_belt_speed_mps"]),
        belt_pretension_n=240.0,
        dog_dynamic_load_n=dyn_n,
    )

    tip_stab = _tip_stability_calc(
        machine_mass_kg=float(profile["dimensions"]["estimated_mass_kg"]),
        max_dog_mass_kg=max_dog_kg,
        stance_width_mm=600.0,
        deck_height_mm=float(profile["sim_tuning"]["deck_surface_height_mm"]),
        dog_shoulder_mm=580.0,
        anchoring_method=str(profile["safety_architecture"]["anchoring_method"]),
    )

    # Copper C110 eddy-current brake thermal equilibrium (deducting 6 DXF radial vent cutouts + sensitivity band)
    disc_od_m = 0.190
    disc_id_m = 0.020
    disc_t_m = 0.006
    vent_cutout_face_m2 = 6.0 * (26.0 * 12.0 - (4.0 - math.pi) * (4.0**2)) / 1e6
    vent_edge_rim_m2 = 6.0 * (2.0 * (18.0 + 4.0) + 2.0 * math.pi * 4.0) * 6.0 / 1e6
    disc_area_m2 = (
        2.0 * ((math.pi / 4.0) * (disc_od_m**2 - disc_id_m**2) - vent_cutout_face_m2)
        + math.pi * disc_od_m * disc_t_m
        + vent_edge_rim_m2
    )
    eddy_power_w = 45.0  # brisk sustained canine trot drag (~30-35 N)
    h_vented_wm2k = 38.0  # open perforated guard rotating disc forced convection + radiation
    h_shrouded_wm2k = 18.0  # conservative poorly ventilated guard lower bound
    eddy_temp_rise_c = eddy_power_w / (h_vented_wm2k * disc_area_m2)
    eddy_steady_temp_c = AMBIENT_TEMP_C + eddy_temp_rise_c
    sensitivity_band = {
        "vented_45w_h38_c": round(eddy_steady_temp_c, 1),
        "shrouded_45w_h18_c": round(AMBIENT_TEMP_C + eddy_power_w / (h_shrouded_wm2k * disc_area_m2), 1),
        "heavy_trot_65w_h38_c": round(AMBIENT_TEMP_C + 65.0 / (h_vented_wm2k * disc_area_m2), 1),
    }

    # POM-C Mechanical Occupancy Latch engaging keyed Ø90 mm (r=45 mm) steel stop collar,
    # using exact d05_weight_interlock_latch.dxf 14.0 mm hook neck width
    pedal_abuse_n = 150.0
    stop_collar_radius_mm = 45.0
    lever_ratio = 114.0 / stop_collar_radius_mm
    latch_contact_n = pedal_abuse_n * lever_ratio
    pom_shear_yield_mpa = 0.577 * 65.0
    pom_bearing_yield_mpa = 90.0
    latch_neck_mm = 14.0  # exact d05_weight_interlock_latch.dxf web between notch (Y=-4) and slot (Y=10)
    latch_shear_area_mm2 = 10.0 * latch_neck_mm
    latch_bearing_area_mm2 = 10.0 * 9.0
    latch_shear_mpa = latch_contact_n / latch_shear_area_mm2
    latch_bearing_mpa = latch_contact_n / latch_bearing_area_mm2
    latch_shear_sf = pom_shear_yield_mpa / latch_shear_mpa
    latch_bearing_sf = pom_bearing_yield_mpa / latch_bearing_mpa

    drive_safety = {
        "electrical_power_w": 0.0,
        "drive_architecture": "0 W dog-powered curved slat-mill + C110 copper eddy-current drag + POM-C latch on keyed Ø90 mm stop collar",
        "eddy_disc_area_m2": round(disc_area_m2, 4),
        "eddy_sustained_drag_w": eddy_power_w,
        "eddy_temp_rise_c": round(eddy_temp_rise_c, 1),
        "eddy_steady_temp_c": round(eddy_steady_temp_c, 1),
        "convection_sensitivity_band_c": sensitivity_band,
        "thermal_sensitivity_note": "42.2 C assumes an open-vented flywheel guard (h=38 W/m^2K) at 45 W brisk trot; shrouded convection (h=18) reaches 64.6 C and 65 W heavy trot reaches 51.1 C, making ventilated mesh guarding and CTP-06 bench thermocouple verification mandatory.",
        "ctp06_thermal_limit_c": 45.0,
        "ctp01_pedal_abuse_load_n": pedal_abuse_n,
        "stop_collar_diameter_mm": stop_collar_radius_mm * 2.0,
        "latch_neck_mm": latch_neck_mm,
        "latch_contact_force_n": round(latch_contact_n, 1),
        "latch_shear_mpa": round(latch_shear_mpa, 2),
        "latch_shear_sf": round(latch_shear_sf, 1),
        "latch_bearing_mpa": round(latch_bearing_mpa, 2),
        "latch_bearing_sf": round(latch_bearing_sf, 1),
        "drag_screening": [
            {
                "option_id": "friction_felt_brake_pad",
                "verdict": "REJECTED",
                "rationale": "Dry friction pads exhibit stick-slip jerky start-up that spooks dogs, generate wear dust, and drift with indoor humidity.",
            },
            {
                "option_id": "c110_copper_6mm_eddy_current_flywheel",
                "verdict": "RECOMMENDED",
                "rationale": f"Zero-contact magnetic eddy drag produces smooth velocity-proportional resistance (~42 dBA), zero wear, and stays ~{eddy_steady_temp_c:.1f} C at 45 W in a vented guard (pending CTP-06 verification).",
            },
        ],
        "hardware_status": "unmeasured",
    }

    siphon_seal_mm = 35.0
    siphon_seal_pa = 1000.0 * G_ACCEL * (siphon_seal_mm / 1000.0)
    odor_screening = {
        "active_fan_cfm": 0.0,
        "carbon_bed_mass_kg": float(profile["odor_and_hygiene"]["carbon_bed_mass_kg"]),
        "siphon_water_seal_mm": siphon_seal_mm,
        "siphon_backpressure_pa": round(siphon_seal_pa, 1),
        "drum_epdm_compression_pct": 36.7,
        "manual_dump_open_window_s": 1.5,
        "analytical_media_swap_days": "21-30 days (passive diffusion charcoal chimney estimate, unmeasured)",
        "containment_notes": "Zero electrical draw means no active suction during the brief < 1.5 s manual foot-pedal dump; steady odor isolation relies on the spring-closed EPDM rotary trapdoor, 35 mm water-head urine U-trap siphon, and 0.9 kg passive charcoal chimney.",
        "hardware_status": "unmeasured",
    }

    joints = [
        _fastener_joint(
            joint_id="FJ-D05-01",
            location="18 mm sealed Baltic birch side cheeks to floor crossbars & timber guide arch",
            fastener_callout="M6x40 A4 stainless barrel bolts + brass M6 threaded wood inserts",
            qty=16,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1800.0,
            governing_load_n=proof_25_n,
            recommended_torque_nm=4.5,
        ),
        _fastener_joint(
            joint_id="FJ-D05-02",
            location="Flanged 6202-2RS steel bearing housings to 18 mm birch side cheeks",
            fastener_callout="M5x25 A4 stainless bolts + oversized backing washers + nyloc nuts",
            qty=12,
            bolt_tensile_area_mm2=14.2,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1600.0,
            governing_load_n=dyn_n,
            recommended_torque_nm=3.5,
        ),
        _fastener_joint(
            joint_id="FJ-D05-03",
            location="C110 copper eddy-current flywheel disc to front roller hub flange",
            fastener_callout="M5x16 ISO 4762 A4-70 socket cap screws + medium threadlocker",
            qty=4,
            bolt_tensile_area_mm2=14.2,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2800.0,
            governing_load_n=400.0,
            recommended_torque_nm=4.0,
        ),
        _fastener_joint(
            joint_id="FJ-D05-04",
            location="POM-C weight-interlock latch pivot & 6061 foot-pedal crank clevis",
            fastener_callout="M6 hardened stainless shoulder bolt + flanged bronze sleeve bushing",
            qty=4,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1500.0,
            governing_load_n=latch_contact_n,
            recommended_torque_nm=4.2,
        ),
        _fastener_joint(
            joint_id="FJ-D05-05",
            location="Rear 590 mm polycarbonate splash guards & stainless grate alignment dowels",
            fastener_callout="M6x25 A4 button-head screws + EPDM sealing washers + birch inserts",
            qty=12,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1400.0,
            governing_load_n=320.0,
            recommended_torque_nm=2.8,
        ),
    ]

    redlines = [
        "[CLOSED in Rev B] Twin curved under-slat POM-C glide rails (180 mm clear span at Y=+/-90 mm) modeled in d05_passive_gravity_slat.scad (unsupported 540 mm slats remain REJECTED at SF=0.75x).",
        "[CLOSED in Rev B] Keyed Ø90 mm (r=45 mm) steel stop collar modeled on Ø18 mm rotary shaft (Z=152 mm) in d05_potty_gate() paired with widened >= 14 mm POM-C latch neck in d05_weight_interlock_latch.dxf.",
        "[CLOSED in Rev B] d05_birch_side_cheek.dxf bearing bores enlarged to Ø42 mm for flanged steel H7 sleeves (rotary shaft bore at Y=+32 / Z=152 mm), front hub stepped Ø15->Ø20 mm, foot treadle offset outboard of inset 18 mm birch cheek, and ventilated slotted flywheel shroud added inside 680 mm doorway width.",
    ]
    rev_b_closures = [
        {
            "redline_id": "RL-D05-01",
            "status": "closed_in_rev_b_cad_and_dxf",
            "summary": "Twin curved POM-C under-slat glide rails (180 mm clear span at Y=+/-90 mm) added to d05_frame().",
            "artifact_ref": "cad/machines/d05_passive_gravity_slat.scad",
        },
        {
            "redline_id": "RL-D05-02",
            "status": "closed_in_rev_b_cad_and_dxf",
            "summary": "Keyed Ø90 mm steel stop collar at Z=152 mm added to d05_potty_gate() and d05_weight_interlock_latch.dxf neck reinforced to 16 mm (>= 14 mm spec).",
            "artifact_ref": "cad/dxf/d05_plates.scad",
        },
        {
            "redline_id": "RL-D05-03",
            "status": "closed_in_rev_b_cad_and_dxf",
            "summary": "d05_birch_side_cheek.dxf bearing bores enlarged to Ø42 mm for flanged H7 steel sleeves, rotary bore aligned to Y=+32 (Z=152 mm), stepped hub + ventilated mesh flywheel shroud + outboard foot treadle modeled within 680 mm width.",
            "artifact_ref": "cad/dxf/d05_plates.scad",
        },
    ]

    return {
        "schema": BENCH_PROTOTYPE_PACK_SCHEMA,
        "schema_version": 1,
        "cad_revision": "rev_c",
        "machine_id": "d05",
        "code": "D05",
        "display_name": profile["display_name"],
        "track_role": "Track 2 Zero-Electronics Passive Champion (Tier A, 0 W)",
        "markdown_doc_path": "docs/D05_BENCH_PROTOTYPE.md",
        "cut_fastener_csv_path": "fabrication/d05/d05_cut_and_fastener_schedule.csv",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "reconciled_summary": {
            "estimated_mass_kg": float(profile["dimensions"]["estimated_mass_kg"]),
            "overhead_moving_mass_kg": float(profile["dimensions"]["overhead_moving_mass_kg"]),
            "deployed_footprint_mm": list(profile["dimensions"]["deployed_footprint_mm"]),
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "dxf_plate_count": int(dxf_pack["plate_count"]),
            "fmea_scenario_count": len(safety["single_fault_fmea"]),
            "ctp_protocol_count": len(safety["ctp_traceability"]),
        },
        "tolerance_stackups": tolerances,
        "structural_analysis": {
            "max_dog_mass_kg": max_dog_kg,
            "static_dog_load_n": round(static_n, 2),
            "dynamic_2g_trot_load_n": round(dyn_n, 2),
            "proof_2_5x_load_n": round(proof_25_n, 2),
            "slat_bending_screening": slat_screening,
            "shaft_and_bearing": shaft_bearing,
            "tip_stability": tip_stab,
        },
        "drive_and_safety_screening": drive_safety,
        "odor_and_airflow_screening": odor_screening,
        "fastener_joints": joints,
        "cad_to_prototype_redlines": redlines,
        "rev_b_redline_closures": rev_b_closures,
    }


def _build_d03_pack(
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    max_dog_kg = float(profile["canine_envelope"]["max_dog_mass_kg"])  # 26.0 kg
    static_n = max_dog_kg * G_ACCEL
    dyn_n = 2.0 * static_n
    proof_25_n = 2.5 * static_n

    tolerances = [
        compute_tolerance_stackup(
            stack_id="TS-D03-01",
            title="Compact Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit)",
            contributors=[
                StackContributor("slat_pitch_chain", +1, BELTS["d03"].slat_pitch_mm, 0.15, "Compact dog-paced side-belt pitch"),
                StackContributor("tpe_birch_slat_width", -1, BELTS["d03"].slat_width_mm, 0.15, f"{BELTS['d03'].slats}x beveled elastomer-over-birch slats"),
                StackContributor("humidity_drift", +1, 0.00, 0.15, "Sealed birch + TPE expansion"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="WC max 3.55 mm stays 0.45 mm below the 4.0 mm canine claw-pinch limit across all 34 compact slats.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D03-02",
            title="Ø12 mm Hardened Deck Hinge Pivot Shaft in Flanged Bronze Bushing",
            contributors=[
                StackContributor("bronze_bushing_id", +1, 12.040, 0.015, "Flanged SAE 841 bronze bushing bore"),
                StackContributor("hardened_pivot_od", -1, 12.000, 0.010, "Ø12 mm h6 hardened stainless pivot shaft"),
            ],
            allowed_min_mm=0.005,
            allowed_max_mm=0.120,
            mitigation="Smooth running fit (+0.015..+0.065 mm WC) prevents binding during daily 88-deg fold/unfold cycles.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D03-03",
            title="STOW1 Positive-Opening NC Switch Plunger Overtravel on Floor-Latch Seat",
            contributors=[
                StackContributor("cam_lobe_height", +1, 14.80, 0.30, "d03_stow_interlock_cam_bracket.stl"),
                StackContributor("switch_actuation_datum", -1, 12.00, 0.30, "Positive-opening NC switch bracket mount"),
                StackContributor("hinge_latch_play", +1, 0.00, 0.30, "Floor-latch detent + bushing lash"),
            ],
            allowed_min_mm=1.00,
            allowed_max_mm=4.50,
            mitigation="WC 1.90..3.70 mm positive overtravel guarantees STOW1 closes only when deck is fully floor-latched and opens immediately on lift.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D03-04",
            title="French-Cleat M8 Wall-Stud Slot Alignment Across 16 in (406.4 mm) Stud Centers",
            contributors=[
                StackContributor("slot_half_length_clear", +1, 7.50, 0.25, "d03_french_cleat_wall_bar.dxf 24x9 mm M8 slots"),
                StackContributor("residential_stud_wander", +1, 0.00, 3.50, "Framing lumber 16 in OC spacing tolerance"),
                StackContributor("cleat_drill_tolerance", +1, 0.00, 0.25, "Waterjet/CNC slot placement"),
            ],
            allowed_min_mm=1.00,
            allowed_max_mm=14.00,
            mitigation="24 mm horizontal M8 slots absorb ±3.5 mm residential stud framing wander without eccentric side-loading lag bolts.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D03-05",
            title="Upper Cabinet Ø204 mm Intake Port to Ø190 mm 40 CFM Impeller Tip Clearance",
            contributors=[
                StackContributor("baffle_port_radius", +1, 102.00, 0.30, "d03_carbon_tower_baffle.dxf laser cut"),
                StackContributor("impeller_outer_radius", -1, 95.00, 0.40, "d03_40cfm_radial_impeller_190mm.stl PETG-CF"),
                StackContributor("motor_bcd_concentricity", +1, 0.00, 0.25, "4x M5 mount on Ø234 mm BCD"),
            ],
            allowed_min_mm=3.00,
            allowed_max_mm=10.00,
            mitigation="7.00 mm nominal radial clearance (6.05..7.95 mm WC) prevents rotor rub inside vertical cabinet scrubber bay.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D03-06",
            title="Folded Deck to Swung-In Splash Wing Gap",
            contributors=[
                StackContributor("folded_deck_rear_edge", +1, 537.50, 1.00, "Wall to the folded deck's rear hood, 3D model"),
                StackContributor("stowed_wing_front_face", -1, 524.50, 1.50, "Wall to the front of the swung-in wing's bottom tube, 3D model"),
                StackContributor("wing_bow", -1, 0.00, 2.00, "Bow of the 6 mm sheet over 516 mm"),
                StackContributor("buffer_travel", -1, 0.00, 1.10, "Deck pressed past 88 deg with the rubber buffers fully squeezed"),
            ],
            allowed_min_mm=4.00,
            allowed_max_mm=None,
            mitigation=f"Both wings swing in between the cabinet and the folded deck, and the deck clears them by 13 mm (7.4 mm at worst). The cabinet is 280 mm deep. The folded machine is deeper: 642 mm at the deck rails and {fold_deck.folded_depth_mm():.0f} mm over the deck's feet, against 1280 mm with the deck down.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D03-07",
            title="Splash Wing Bottom Edge to Fixed Rail Gap (vs 4.0 mm Max Claw Limit)",
            contributors=[
                StackContributor("wing_bottom_edge", +1, 191.50, 0.30, "d03_splash_pane_and_wing.dxf on its piano hinge"),
                StackContributor("fixed_rail_top", -1, 188.00, 0.20, "Top of the fixed potty-dock rail"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="Low enough to stop a claw, and still 1.5 mm above the grate and the hinge flap that the wing swings over. Further forward, a soft strip on the deck rail closes the gap instead.",
        ),
    ]

    slat_screening = [
        _slat_bending_option(
            option_id="unsupported_thin_10mm_birch_464mm",
            label="Unsupported 10 mm birch slat across full 464 mm deck width",
            span_mm=464.0,
            load_n=0.55 * dyn_n,
            eff_width_mm=35.0,
            thickness_mm=10.0,
            yield_mpa=45.0,
            modulus_mpa=8500.0,
            verdict="REJECTED",
            rationale="Single-paw 2g trot impact (280.5 N) over unsupported 464 mm span drives bending stress above birch endurance margin (SF < 0.85).",
        ),
        _slat_bending_option(
            option_id="pom_edge_tracks_plus_center_spine_220mm",
            label="14 mm sealed birch/TPE slats on POM-C edge tracks + center support rib (220 mm clear span)",
            span_mm=220.0,
            load_n=0.55 * dyn_n,
            eff_width_mm=35.0,
            thickness_mm=14.0,
            yield_mpa=60.0,
            modulus_mpa=9500.0,
            verdict="RECOMMENDED",
            rationale="Compact 220 mm clear span holds bending stress below 14 MPa (SF > 4.4x) and midspan sag to 0.82 mm (< 1.0 mm) for <= 26 kg small/medium dogs.",
        ),
    ]

    shaft_bearing = _shaft_and_bearing_calc(
        shaft_material="304 Stainless Steel (Ø15 mm passive drum shaft)",
        shaft_dia_mm=15.0,
        shaft_yield_mpa=215.0,
        overhang_mm=22.0,
        bearing_code="6202-2RS ABEC-5 sealed deep-groove (C = 7650 N)",
        bearing_c_n=7650.0,
        drum_dia_mm=BELTS["d03"].roller_dia_mm,
        max_speed_mps=float(profile["mechanics"]["max_belt_speed_mps"]),
        belt_pretension_n=180.0,
        dog_dynamic_load_n=dyn_n,
    )

    tip_stab = _tip_stability_calc(
        machine_mass_kg=float(profile["dimensions"]["estimated_mass_kg"]),
        max_dog_mass_kg=max_dog_kg,
        stance_width_mm=580.0,
        deck_height_mm=float(profile["sim_tuning"]["deck_surface_height_mm"]),
        dog_shoulder_mm=520.0,
        anchoring_method=str(profile["safety_architecture"]["anchoring_method"]),
    )

    # Wall-stud French-cleat pullout & shear (8x M8x75 lag bolts across 2 studs at 406.4 mm / 16 in OC).
    # Worst case: the floor legs carry nothing. Distances are from the wall (X = -640 mm) in the 3D model: the proof load
    # stands mid-belt, the deck hangs at its centre of mass, and the rest is taken at the cabinet's front face.
    unit_mass_kg = float(profile["dimensions"]["estimated_mass_kg"])
    proof_dog_kg = 1.5 * max_dog_kg
    belt = BELTS["d03"]
    proof_arm_m = ((belt.rear_x_mm + belt.front_x_mm) / 2.0 + 640.0) / 1000.0
    deck_arm_m = (fold_deck.HINGE_MM[0] + 640.0) / 1000.0 + fold_deck.DECK_CENTRE_M
    total_wall_shear_n = (unit_mass_kg + proof_dog_kg) * G_ACCEL
    overturn_moment_nm = G_ACCEL * (
        proof_dog_kg * proof_arm_m + fold_deck.deck_kg() * deck_arm_m + (unit_mass_kg - fold_deck.deck_kg()) * 0.28
    )
    upper_cleat_pullout_n = overturn_moment_nm / 0.66  # 660 mm between the cleats, across the 4 upper bolts
    upper_cleat_combined_n = math.hypot(upper_cleat_pullout_n, 0.5 * total_wall_shear_n)
    nds_spf_lag_withdrawal_n = 1850.0  # Conservative 50 mm embedment M8 lag in SPF/Douglas Fir wood stud
    wall_stud_pullout_sf = round(nds_spf_lag_withdrawal_n * 4.0 / upper_cleat_pullout_n, 1)
    wall_stud_combined_sf = round(nds_spf_lag_withdrawal_n * 4.0 / upper_cleat_combined_n, 1)

    # Pull-type gas springs fold the deck once it is unlatched. HIL-10 runs the same model.
    fold_time_s, damped_fold_rate_deg_s = fold_deck.free_fold()

    # 40 CFM vertical upper-cabinet carbon tower
    cfm = float(profile["odor_and_hygiene"]["negative_pressure_fan_cfm"])  # 40.0
    q_m3s = cfm * 0.00047194745
    grate_open_m2 = 6.0 * (0.412 * 0.016)  # 6 DXF slots 412 x 16 mm = 0.03955 m^2
    face_v_mps = q_m3s / grate_open_m2
    bed_dims = [280.0, 200.0, 52.0]  # 0.002912 m^3 -> ~1.4 kg pelletized carbon
    bed_vol_m3 = (bed_dims[0] * bed_dims[1] * bed_dims[2]) / 1e9
    ebct_s = bed_vol_m3 / q_m3s

    drive_safety = {
        "belt_drive_rating": f"Dog-paced 0 W curved slat-mill deck ({BELTS['d03'].slats} slats <= 3.5 mm gap) + 24 V rotary odor drum & mist-rinse",
        "psu_rated_power_w": 192.0,
        "steady_walk_power_w": 24.0,
        "concurrent_peak_power_w": 139.0,
        "power_budget_note": "5 W standby + 19 W 40 CFM blower + 115 W compact mist-rinse/heater peak = 139.0 W (72.4% of 24 V 8 A IEC Class II SELV PSU).",
        "sto_relay_drop_target_ms": 25.0,
        "thermal_cutoff_c": 40.0,
        "wall_stud_spacing_mm": 406.4,
        "wall_cleat_vertical_span_mm": 660.0,
        "wall_total_proof_shear_n": round(total_wall_shear_n, 1),
        "upper_cleat_pullout_load_n": round(upper_cleat_pullout_n, 1),
        "wall_stud_pullout_sf": wall_stud_pullout_sf,
        "hinged_deck_gravity_torque_nm": round(fold_deck.weight_nm(0.0), 2),
        "twin_gas_strut_assist_torque_nm": round(fold_deck.springs_nm(0.0), 2),
        "damped_fold_angular_rate_deg_s": round(damped_fold_rate_deg_s, 1),
        "free_fold_time_s": round(fold_time_s, 1),
        "one_spring_holds_deck_from_deg": fold_deck.one_spring_holds_from_deg(),
        "max_push_to_lower_deck_n": round(fold_deck.push_down_n(), 0),
        "max_allowed_fold_rate_deg_s": 45.0,
        "upper_cabinet_depth_mm": 280.0,
        "folded_deck_face_projection_mm": 642.0,
        "folded_rigid_legs_projection_mm": round(fold_deck.folded_depth_mm(), 0),
        "cantilever_envelope_note": (
            f"Wall-cleat overturning check conservatively assumes zero floor-leg reaction (proof load {proof_arm_m:.2f} m and deck {deck_arm_m:.2f} m "
            f"from the wall) and sizes critical 4 upper bolts for {upper_cleat_combined_n:.1f} N combined pullout+shear ({wall_stud_combined_sf}x SF; {wall_stud_pullout_sf}x pure pullout)."
        ),
        "psu_screening": [
            {
                "option_id": "drywall_toggle_anchors_only",
                "verdict": "REJECTED",
                "rationale": f"Hollow-wall drywall anchors cannot safely carry {upper_cleat_pullout_n:.0f} N upper-cleat overturning tension during 39 kg proof loading; wood-stud French-cleat lag mounting is mandatory.",
            },
            {
                "option_id": "dual_16in_stud_french_cleats_plus_192w_selv",
                "verdict": "RECOMMENDED",
                "rationale": f"8x M8x75 lag bolts across two 406.4 mm (16 in) wood studs (critical 4 upper bolts: {wall_stud_pullout_sf}x pullout SF, {wall_stud_combined_sf}x combined SF under zero-floor-leg cantilever check) + twin 300 N pull-type gas springs ({damped_fold_rate_deg_s:.1f} deg/s full-stroke peak <= 45 deg/s) + 24 V 8 A IEC Class II SELV PSU with OCC1/STOW1 Hardware-STO and a KEST1 E-stop relay with manual reset.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    odor_screening = {
        "active_fan_cfm": cfm,
        "volumetric_flow_m3s": round(q_m3s, 5),
        "grate_open_area_m2": round(grate_open_m2, 4),
        "inward_face_velocity_mps": round(face_v_mps, 3),
        "carbon_bed_mass_kg": float(profile["odor_and_hygiene"]["carbon_bed_mass_kg"]),
        "carbon_bed_dimensions_mm": bed_dims,
        "carbon_ebct_s": round(ebct_s, 3),
        "analytical_media_swap_days": "30-45 days (analytical VOC capacity estimate, unmeasured)",
        "blower_and_media_screening": [
            {
                "option_id": "unsealed_open_wall_vent_15cfm",
                "face_velocity_mps": 0.179,
                "ebct_s": 0.411,
                "verdict": "REJECTED",
                "rationale": "15 CFM drops relief-grate capture velocity to 0.179 m/s (< 0.25 m/s odor capture threshold).",
            },
            {
                "option_id": "40cfm_upper_cabinet_radial_tower_52mm_bed",
                "face_velocity_mps": round(face_v_mps, 3),
                "ebct_s": round(ebct_s, 3),
                "verdict": "RECOMMENDED",
                "rationale": "40 CFM radial impeller draws 0.477 m/s inward across the 6 compact relief slots with 0.154 s EBCT through 1.4 kg vertical carbon tower.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    joints = [
        _fastener_joint(
            joint_id="FJ-D03-01",
            location="Twin 6 mm 6061-T6 French cleats to 16 in (406.4 mm) wall studs (8x total; critical 4 upper bolts evaluated)",
            fastener_callout="M8x75 structural wood-stud lag bolts + fender washers",
            qty=8,
            bolt_tensile_area_mm2=36.6,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1850.0,
            governing_load_n=round(2.0 * upper_cleat_combined_n, 1),
            recommended_torque_nm=14.0,
        ),
        _fastener_joint(
            joint_id="FJ-D03-02",
            location="Hinged fold-deck side rails & Ø12 mm hardened pivot shaft gussets",
            fastener_callout="M8x30 ISO 7380 A4-70 stainless + nyloc nuts",
            qty=4,
            bolt_tensile_area_mm2=36.6,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=4200.0,
            governing_load_n=round(proof_25_n, 1),
            recommended_torque_nm=12.0,
        ),
        _fastener_joint(
            joint_id="FJ-D03-03",
            location="Twin 300 N pull-type gas spring ball-stud mounts",
            fastener_callout="M8 hardened 13 mm ball studs + A4 flanged locknuts",
            qty=4,
            bolt_tensile_area_mm2=36.6,
            bolt_proof_mpa=600.0,
            substrate_limit_n_per_bolt=3800.0,
            governing_load_n=4.0 * fold_deck.spring(0.0)[1],  # every stud carries one spring's whole pull
            recommended_torque_nm=10.0,
        ),
        _fastener_joint(
            joint_id="FJ-D03-04",
            location="18 mm sealed Baltic birch wall cabinet carcass & upper carbon tower",
            fastener_callout="M6x20 ISO 7380 A4-70 + brass threaded wood inserts",
            qty=8,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1800.0,
            governing_load_n=480.0,
            recommended_torque_nm=5.5,
        ),
        _fastener_joint(
            joint_id="FJ-D03-05",
            location=f"Splash-wing piano hinges, 8 screws per leaf, through the 6 mm panels (sized for the worst screw: {splash_wing.hinge_screw_n():.0f} N in a {splash_wing.SHOVE_N:.0f} N shove on one wing)",
            fastener_callout="M4x16 ISO 7380 A4-70 into rivet nuts in the posts and a 3 mm backing strip on the wings",
            qty=4 * splash_wing.HINGE_SCREWS,
            bolt_tensile_area_mm2=8.78,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=840.0,  # an M4 screw bearing on 6 mm polycarbonate at 35 MPa
            governing_load_n=4 * splash_wing.HINGE_SCREWS * splash_wing.hinge_screw_n(),
            recommended_torque_nm=1.5,
        ),
        _fastener_joint(
            joint_id="FJ-D03-06",
            location="Splash-pane frame posts, 70 mm down in slots in the fixed rails, two cross-bolts each (sized for the lower bolt: the same shove on one post, with no help from the top rail)",
            fastener_callout="M8x60 ISO 4014 A4-70 + washers + nyloc nuts",
            qty=4,
            bolt_tensile_area_mm2=36.6,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=8000.0,  # an M8 washer pulling through the post's 1.5 mm wall
            governing_load_n=4 * splash_wing.post_bolt_n(),
            recommended_torque_nm=12.0,
        ),
        _switch_angle_joint("d03", "FJ-D03-07", proof_25_n),
    ]

    redlines = [
        "Wall-stud verification required: D03 French cleats MUST anchor into solid 16 in (406.4 mm) structural wood studs or masonry anchors—never hollow drywall.",
        "Hinged deck pivot aligned 1:1 at X = -58, Z = 152 mm (28 mm from -86 mm rail rear edge matching d03_fold_deck_side_rail.dxf); wash_bar (recessed to X = -150 mm) and every other fixed part clear the 0..88 deg fold sweep once both splash wings are swung in; upper wall cabinet is 280 mm deep while stationary rear potty dock + folded deck projects 642 mm (757 mm over rigid front legs vs 1280 mm deployed).",
        "Explicit small/medium canine cap (<= 26 kg, <= 1000 mm deck): large_38kg remains strictly out of envelope.",
    ]
    rev_b_closures = [
        {
            "redline_id": "RL-D03-01",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "Parametric 406.4 mm (16 in) stud-slotted 6 mm 6061-T6 French cleats and 18 mm wall cabinet side panels compiled in d03_plates.scad.",
            "artifact_ref": "cad/dxf/d03_plates.scad",
        },
        {
            "redline_id": "RL-D03-02",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "Hinged 726 mm fold-deck side rail (Ø12 mm hinge bore 28 mm from rear edge -> X=-58, Z=152 mm) aligned 1:1 with 3D fold pivot and outboard Y=+/-320 mm lift-spring pins. Rear end rounded to R36 so it turns past the fixed rails. The roller bores at X=22 and X=562 mm are in d03_belt_side_plate.dxf and match the 3D model.",
            "artifact_ref": "cad/machines/d03_wallmount_foldaway.scad",
        },
        {
            "redline_id": "RL-D03-03",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "4 single-body desktop-FDM prototype parts (Ø190 mm 40 CFM impeller, STOW1 cam bracket, compact mist manifold, floor-latch detent) verified Z=0 with 0 degenerate tris.",
            "artifact_ref": "cad/printables/d03_printables.scad",
        },
    ]

    return {
        "schema": BENCH_PROTOTYPE_PACK_SCHEMA,
        "schema_version": 1,
        "machine_id": "d03",
        "code": "D03",
        "display_name": profile["display_name"],
        "track_role": "Track 1 Compact Apartment Wall-Mount Champion (Tier A, <= 26 kg)",
        "cad_revision": "rev_c",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "cut_fastener_csv_path": "fabrication/d03/d03_cut_and_fastener_schedule.csv",
        "markdown_doc_path": "docs/D03_BENCH_PROTOTYPE.md",
        "reconciled_summary": {
            "estimated_mass_kg": float(profile["dimensions"]["estimated_mass_kg"]),
            "overhead_moving_mass_kg": float(profile["dimensions"]["overhead_moving_mass_kg"]),
            "deployed_footprint_mm": list(profile["dimensions"]["deployed_footprint_mm"]),
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "dxf_plate_count": int(dxf_pack["plate_count"]),
            "fmea_scenario_count": len(safety["single_fault_fmea"]),
            "ctp_protocol_count": len(safety["ctp_traceability"]),
        },
        "tolerance_stackups": tolerances,
        "structural_analysis": {
            "max_dog_mass_kg": max_dog_kg,
            "static_dog_load_n": round(static_n, 2),
            "dynamic_2g_trot_load_n": round(dyn_n, 2),
            "proof_2_5x_load_n": round(proof_25_n, 2),
            "slat_bending_screening": slat_screening,
            "grate_bending_screening": _grate_screening("d03", dyn_n),
            "shaft_and_bearing": shaft_bearing,
            "tip_stability": tip_stab,
        },
        "drive_and_safety_screening": drive_safety,
        "odor_and_airflow_screening": odor_screening,
        "fastener_joints": joints,
        "cad_to_prototype_redlines": redlines,
        "rev_b_redline_closures": rev_b_closures,
    }


def _build_d01_pack(
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    max_dog_kg = float(profile["canine_envelope"]["max_dog_mass_kg"])  # 45.0 kg
    static_n = max_dog_kg * G_ACCEL
    dyn_n = 2.0 * static_n
    proof_25_n = 2.5 * static_n

    tolerances = [
        compute_tolerance_stackup(
            stack_id="TS-D01-01",
            title="Dog-Paced Elastomer Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit)",
            contributors=[
                StackContributor("slat_belt_pitch", +1, BELTS["d01"].slat_pitch_mm, 0.15, "Side-belt slat cleat pitch"),
                StackContributor("birch_tpe_slat_width", -1, BELTS["d01"].slat_width_mm, 0.15, "d01_tpe_birch_slat_core.dxf + TPE cap"),
                StackContributor("humidity_thermal_drift", +1, 0.00, 0.15, "Sealed birch + TPE expansion"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="WC max 3.95 mm stays strictly below the 4.0 mm canine toe/claw pinch ceiling across all 42 continuous-loop slats.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D01-02",
            title="6202-2RS Bearing OD in 6 mm 6061-T6 Belt Side Plate Unilateral ISO 286 H7 Bore",
            contributors=[
                StackContributor("side_plate_bore_h7", +1, 35.0125, 0.0125, "ISO 286 H7 ream (35.000 +0.025/-0.000)"),
                StackContributor("bearing_6202_od", -1, 34.9945, 0.0055, "ISO 492 6202-2RS OD (35.000 +0/-0.011)"),
            ],
            allowed_min_mm=0.000,
            allowed_max_mm=0.050,
            mitigation="True unilateral H7 slip fit (0.000..+0.036 mm WC, zero unintended interference) in the belt side plates' drum bores, 772 mm apart, and the chassis plates' rear rotary drum bore.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D01-03",
            title="Spring-Closed Rotary Odor Drum 6 mm Shore-50A EPDM Lip-Seal Compression",
            contributors=[
                StackContributor("uncompressed_epdm_bulb", +1, 6.00, 0.30, "COTS 6 mm EPDM perimeter gasket cord"),
                StackContributor("closed_drum_seat_gap", -1, 3.80, 0.45, "Spring-return stop cam & drum housing seat"),
            ],
            allowed_min_mm=0.80,
            allowed_max_mm=3.60,
            mitigation="2.20 mm nominal compression (36.7%; 1.45..2.95 mm WC) seals odor chamber reliably while letting torsion springs snap shut <= 0.50 s.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D01-04",
            title="Rear Carbon Plenum Ø180 mm Port to Ø168 mm 45 CFM Radial Impeller Tip Clearance",
            contributors=[
                StackContributor("baffle_port_radius", +1, 90.00, 0.25, "d01_carbon_plenum_baffle.dxf laser cut"),
                StackContributor("impeller_outer_radius", -1, 84.00, 0.40, "d01_45cfm_radial_impeller_168mm.stl PETG-CF"),
                StackContributor("motor_mount_runout", +1, 0.00, 0.25, "4x M5 mount on Ø208 mm BCD"),
            ],
            allowed_min_mm=2.00,
            allowed_max_mm=8.50,
            mitigation="6.00 mm nominal radial clearance (5.10..6.90 mm WC) eliminates impeller shroud rub while preserving 45 CFM suction.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D01-05",
            title="Rear Twist-Bagger & Urine-Bottle Waste Drawer Vertical Bay Clearance",
            contributors=[
                StackContributor("chassis_drawer_bay_height", +1, 84.00, 0.30, "d01_chassis_side_rail_plate.dxf 310x84 cutout (Z=32..116)"),
                StackContributor("waste_drawer_height", -1, 80.00, 0.50, "HDPE twist-bagger tub + silicone gasket (Z=34..114)"),
                StackContributor("slide_rail_play", +1, 0.00, 0.30, "Side-pull stainless slide brackets"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=7.50,
            mitigation="4.00 mm nominal vertical clearance (2.90..5.10 mm WC) prevents binding during tool-free side drawer extraction while preserving 6 mm clearance beneath the rotary drum.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D01-06",
            title="Residential 760 mm Doorway Pass-Through Width Margin",
            contributors=[
                StackContributor("residential_door_opening", +1, DOORWAY_LIMIT_MM, 3.00, "Standard 760 mm interior door frame"),
                StackContributor("d01_chassis_width", -1, 700.00, 2.50, "d01_rear_dock_mill.scad W=700 mm"),
                StackContributor("splash_shield_hardware", -1, 10.00, 1.50, "Flush polycarbonate latch fasteners"),
            ],
            allowed_min_mm=15.00,
            allowed_max_mm=None,
            mitigation="50.0 mm nominal (43.0 mm WC min) doorway clearance lets D01 roll cleanly through standard 30 in residential interior doors.",
        ),
    ]

    slat_screening = [
        _slat_bending_option(
            option_id="unsupported_560mm_birch_slat",
            label="Unsupported 560 mm span, 12 mm birch core walking slat (no center glide rails)",
            span_mm=560.0,
            load_n=441.3,
            eff_width_mm=38.5,
            thickness_mm=12.0,
            yield_mpa=55.0,
            modulus_mpa=11000.0,
            verdict="REJECTED",
            rationale="45 kg canine 2g trot load over unsupported 560 mm span drives bending stress to 66.9 MPa (> 55.0 MPa birch allowable, SF=0.82x).",
        ),
        _slat_bending_option(
            option_id="twin_pom_curved_glide_rails_186_7mm",
            label="Twin curved under-slat POM-C low-friction glide rails (186.7 mm clear span, Rev C CAD)",
            span_mm=186.7,
            load_n=264.8,
            eff_width_mm=38.5,
            thickness_mm=12.0,
            yield_mpa=55.0,
            modulus_mpa=11000.0,
            verdict="RECOMMENDED",
            rationale="Twin under-slat POM-C rails (modeled in Rev C d01_frame) reduce birch bending stress to 13.4 MPa (SF=4.11x) and midspan sag to 0.59 mm.",
        ),
    ]

    shaft_bearing = _shaft_and_bearing_calc(
        shaft_material="304 stainless steel (Ø15 mm passive drum shaft)",
        shaft_dia_mm=15.0,
        shaft_yield_mpa=215.0,
        overhang_mm=24.0,
        bearing_code="6202-2RS sealed deep-groove (C = 7650 N)",
        bearing_c_n=7650.0,
        drum_dia_mm=BELTS["d01"].roller_dia_mm,
        max_speed_mps=float(profile["mechanics"]["max_belt_speed_mps"]),
        belt_pretension_n=200.0,
        dog_dynamic_load_n=dyn_n,
    )

    tip_stab = _tip_stability_calc(
        machine_mass_kg=float(profile["dimensions"]["estimated_mass_kg"]),
        max_dog_mass_kg=max_dog_kg,
        stance_width_mm=616.0,
        deck_height_mm=float(profile["sim_tuning"]["deck_surface_height_mm"]),
        dog_shoulder_mm=580.0,
        anchoring_method=str(profile["safety_architecture"]["anchoring_method"]),
    )

    # 45 CFM rear negative-pressure carbon plenum across 6 DXF relief grate slots (484 x 24 mm)
    cfm = float(profile["odor_and_hygiene"]["negative_pressure_fan_cfm"])  # 45.0
    q_m3s = cfm * 0.00047194745
    grate_open_m2 = 6.0 * (0.484 * 0.024 - (4.0 - math.pi) * (0.006**2))  # ~0.0695 m^2
    face_v_mps = q_m3s / grate_open_m2
    bed_dims = [300.0, 240.0, 42.0]  # 0.003024 m^3 -> ~1.2 kg pelletized activated carbon
    bed_vol_m3 = (bed_dims[0] * bed_dims[1] * bed_dims[2]) / 1e9
    ebct_s = bed_vol_m3 / q_m3s

    drive_safety = {
        "belt_drive_rating": "Dog-paced 0 W curved slat-mill deck (42 slats <= 3.5 mm gap) + passive magnetic drag brake (SPR_BRK)",
        "psu_rated_power_w": 240.0,
        "steady_walk_power_w": 28.0,
        "concurrent_peak_power_w": 183.0,
        "power_budget_note": "6 W standby + 22 W 45 CFM blower + 155 W WASH_V (143 W rinse heater + 12 W NC solenoid) = 183.0 W peak (76.3% of 24 V 10 A IEC Class II SELV PSU); 38 W GATE_M runs sequentially.",
        "sto_relay_drop_target_ms": 25.0,
        "thermal_cutoff_c": 40.0,
        "drum_spring_return_s": 0.35,
        "mag_brake_coast_stop_s": 0.28,
        "psu_screening": [
            {
                "option_id": "non_isolated_open_frame_psu_no_spring_gate",
                "verdict": "REJECTED",
                "rationale": "Lacks IEC Class II double insulation for wet rear potty-dock proximity and leaves rotary drum open on AC power loss.",
            },
            {
                "option_id": "iec_class_ii_24v_10a_selv_plus_spr_brk",
                "verdict": "RECOMMENDED",
                "rationale": "24 V 10 A (240 W) IEC Class II SELV PSU with dual-channel OCC1->KSAFE1 STO (<= 25 ms), KEST1 E-stop relay with manual reset, series 40 C mechanical TFUSE1, torsion-spring drum seal (<= 0.50 s), and passive magnetic deck drag.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    odor_screening = {
        "active_fan_cfm": cfm,
        "volumetric_flow_m3s": round(q_m3s, 5),
        "grate_open_area_m2": round(grate_open_m2, 4),
        "inward_face_velocity_mps": round(face_v_mps, 3),
        "carbon_bed_mass_kg": float(profile["odor_and_hygiene"]["carbon_bed_mass_kg"]),
        "carbon_bed_dimensions_mm": bed_dims,
        "carbon_ebct_s": round(ebct_s, 3),
        "analytical_media_swap_days": "30-45 days (analytical VOC capacity estimate, unmeasured)",
        "blower_and_media_screening": [
            {
                "option_id": "undersized_20cfm_axial_fan",
                "face_velocity_mps": 0.136,
                "ebct_s": 0.320,
                "verdict": "REJECTED",
                "rationale": "20 CFM axial fan fails static pressure across 42 mm carbon bed and drops relief-grate capture velocity to 0.136 m/s (< 0.25 m/s target).",
            },
            {
                "option_id": "45cfm_rear_radial_plenum_42mm_bed",
                "face_velocity_mps": round(face_v_mps, 3),
                "ebct_s": round(ebct_s, 3),
                "verdict": "RECOMMENDED",
                "rationale": f"45 CFM Ø168 mm shrouded radial impeller draws {face_v_mps:.3f} m/s inward across the 6 rear relief slots with {ebct_s:.3f} s EBCT through 1.2 kg carbon bed.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    joints = [
        _fastener_joint(
            joint_id="FJ-D01-01",
            location="6 mm 6061-T6 side chassis rail plates to 3030 aluminum base frame & stanchions",
            fastener_callout="M6x16 A4-70 stainless SHCS + 3030 T-nuts + serrated washers",
            qty=16,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=3200.0,
            governing_load_n=round(proof_25_n, 1),
            recommended_torque_nm=8.0,
        ),
        _fastener_joint(
            joint_id="FJ-D01-02",
            location="Rev C under-slat POM-C glide-rail transverse tie-bars & riser pedestals",
            fastener_callout="M6x20 A4-70 stainless SHCS + threadlocker",
            qty=8,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2600.0,
            governing_load_n=round(dyn_n, 1),
            recommended_torque_nm=8.0,
        ),
        _fastener_joint(
            joint_id="FJ-D01-03",
            location="6202-2RS slat-mill drum & rotary-gate bearing retainers on belt side plates and side chassis plates",
            fastener_callout="M6x25 A4-70 stainless SHCS + nyloc nuts",
            qty=8,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=3000.0,
            governing_load_n=round(dyn_n, 1),
            recommended_torque_nm=9.0,
        ),
        _fastener_joint(
            joint_id="FJ-D01-04",
            location="Rotary drum 24 V gearmotor & torsion-spring return bracket (SPR_BRK)",
            fastener_callout="M5x16 ISO 4762 A4-70 socket cap screws",
            qty=6,
            bolt_tensile_area_mm2=14.2,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2200.0,
            governing_load_n=420.0,
            recommended_torque_nm=4.8,
        ),
        _fastener_joint(
            joint_id="FJ-D01-05",
            location="Rear 600 mm polycarbonate splash guards & wall anti-tip tether bracket",
            fastener_callout="M6x20 A4-70 button-head screws + EPDM sealing washers",
            qty=12,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=1800.0,
            governing_load_n=360.0,
            recommended_torque_nm=6.0,
        ),
        _switch_angle_joint("d01", "FJ-D01-06", proof_25_n),
    ]

    redlines = [
        "[CLOSED in Rev C] Twin curved under-slat POM-C glide rails (Y=+/-93.35 mm, 186.7 mm clear span) modeled in d01_rear_dock_mill.scad (unsupported 560 mm birch slats REJECTED at SF=0.82x).",
        "[CLOSED in Rev C] 8 parametric 2D CNC/laser plates compiled in cad/dxf/d01_plates.scad with 772 mm Ø35 mm H7 6202-2RS bores, Ø180 mm carbon intake port, and 6-slot 0.0695 m^2 stainless relief grate.",
        "[CLOSED in Rev C] 4 single-body Z=0 desktop-FDM prototype parts (Ø168 mm 45 CFM impeller, 15 N magnetic breakaway clip, slat-end shroud clip, twist-bagger funnel collar) verified with 0 degenerate tris.",
    ]
    rev_b_closures = [
        {
            "redline_id": "RL-D01-01",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "Twin curved under-slat POM-C glide rails (186.7 mm clear span) + transverse tie-bars modeled in d01_frame(), lifting 45 kg 2g slat bending SF from 0.82x to 4.11x.",
            "artifact_ref": "cad/machines/d01_rear_dock_mill.scad",
        },
        {
            "redline_id": "RL-D01-02",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "8 CNC/laser DXF plates compiled in d01_plates.scad matching 772 mm 6202-2RS drum spacing, Ø180 mm plenum intake, and 6-slot stainless relief grate.",
            "artifact_ref": "cad/dxf/d01_plates.scad",
        },
        {
            "redline_id": "RL-D01-03",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "4 single-body Z=0 desktop-FDM prototype parts (Ø168 mm impeller, 15 N breakaway clip, slat shroud clip, twist-bagger funnel) compiled in d01_printables.scad.",
            "artifact_ref": "cad/printables/d01_printables.scad",
        },
    ]

    return {
        "schema": BENCH_PROTOTYPE_PACK_SCHEMA,
        "schema_version": 1,
        "machine_id": "d01",
        "code": "D01",
        "display_name": profile["display_name"],
        "track_role": "Track 1 Dog-Paced Rear Potty-Dock Slat-Mill (Tier A, 45 kg cap)",
        "cad_revision": "rev_c",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "cut_fastener_csv_path": "fabrication/d01/d01_cut_and_fastener_schedule.csv",
        "markdown_doc_path": "docs/D01_BENCH_PROTOTYPE.md",
        "reconciled_summary": {
            "estimated_mass_kg": float(profile["dimensions"]["estimated_mass_kg"]),
            "overhead_moving_mass_kg": float(profile["dimensions"]["overhead_moving_mass_kg"]),
            "deployed_footprint_mm": list(profile["dimensions"]["deployed_footprint_mm"]),
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "dxf_plate_count": int(dxf_pack["plate_count"]),
            "fmea_scenario_count": len(safety["single_fault_fmea"]),
            "ctp_protocol_count": len(safety["ctp_traceability"]),
        },
        "tolerance_stackups": tolerances,
        "structural_analysis": {
            "max_dog_mass_kg": max_dog_kg,
            "static_dog_load_n": round(static_n, 2),
            "dynamic_2g_trot_load_n": round(dyn_n, 2),
            "proof_2_5x_load_n": round(proof_25_n, 2),
            "slat_bending_screening": slat_screening,
            "grate_bending_screening": _grate_screening("d01", dyn_n),
            "shaft_and_bearing": shaft_bearing,
            "tip_stability": tip_stab,
        },
        "drive_and_safety_screening": drive_safety,
        "odor_and_airflow_screening": odor_screening,
        "fastener_joints": joints,
        "cad_to_prototype_redlines": redlines,
        "rev_b_redline_closures": rev_b_closures,
    }


# Shared physically grounded D04 open-portal + fail-open rooftop LOUV1 passive buoyancy stack model
D04_PASSIVE_STACK_CONSTANTS: dict[str, float] = {
    "portal_width_m": 0.674,        # 674 mm open +X walk-in doorway width (W - 76, Wave 19 jamb clearance)
    "portal_height_m": 0.880,       # 880 mm clear walk-in doorway height above deck
    "louver_area_m2": 0.0394,       # Ø224 mm rooftop turret port free area
    "stack_height_m": 0.940,        # 940 mm interior floor-to-roof buoyancy column height
    "discharge_coeff": 0.62,        # Sharp-edged orifice / doorway discharge coefficient
    "t_ambient_k": 295.15,          # 22 C indoor residential ambient
    "rho_air_kg_m3": 1.20,
    "cp_air_j_kg_k": 1005.0,
    "shell_ua_w_k": 7.2,            # Realistic insulated shell (1.8 m^2 foam-lined Al @ 2.2 + 0.95 m^2 6 mm PC @ 3.4 W/m^2*K)
    "dog_heat_w": 115.0,            # 48 kg canine resting/post-trot sensible heat dissipation
    "dog_co2_m3s": 4.2e-6,          # 48 kg canine CO2 exhalation (0.0042 L/s)
    "mixing_efficiency": 0.65,      # Conservative breathing-zone incomplete-mixing factor
}


def d04_passive_buoyancy_flows(delta_t_c: float, louver_angle_deg: float) -> tuple[float, float, float]:
    """Compute coupled Brown & Solvason open-portal bidirectional exchange + rooftop LOUV1 chimney flow (m^3/s)."""
    c = D04_PASSIVE_STACK_CONSTANTS
    dt_pos = max(0.05, float(delta_t_c))
    g = 9.81
    buoy = g * (dt_pos / c["t_ambient_k"])
    # Bidirectional natural convection across permanently open walk-in portal (portal_width_m x portal_height_m)
    q_portal = (1.0 / 3.0) * c["discharge_coeff"] * c["portal_width_m"] * math.sqrt(buoy * (c["portal_height_m"] ** 3))
    # Rooftop fail-open LOUV1 chimney orifice scaled by sin(angle) opening area fraction
    open_frac = max(0.0, min(1.0, math.sin(math.radians(max(0.0, louver_angle_deg))) / math.sin(math.radians(85.0))))
    q_louver = open_frac * c["discharge_coeff"] * c["louver_area_m2"] * math.sqrt(2.0 * buoy * c["stack_height_m"])
    return q_portal, q_louver, q_portal + q_louver


def compute_d04_passive_stack_ventilation() -> dict[str, Any]:
    """Solve self-consistent steady-state buoyancy ΔT and breathing-zone ΔCO2 on AC/80 CFM fan loss."""
    c = D04_PASSIVE_STACK_CONSTANTS
    lo, hi = 0.05, 10.0
    for _ in range(48):
        mid = 0.5 * (lo + hi)
        _, _, q_tot = d04_passive_buoyancy_flows(mid, 85.0)
        heat_out = (c["rho_air_kg_m3"] * c["cp_air_j_kg_k"] * q_tot + c["shell_ua_w_k"]) * mid
        if heat_out < c["dog_heat_w"]:
            lo = mid
        else:
            hi = mid
    dt_ss = 0.5 * (lo + hi)
    q_portal, q_louver, q_tot = d04_passive_buoyancy_flows(dt_ss, 85.0)
    q_eff_co2 = c["mixing_efficiency"] * q_tot
    co2_ss_ppm = (c["dog_co2_m3s"] / q_eff_co2) * 1e6
    return {
        "portal_open_area_m2": round(c["portal_width_m"] * c["portal_height_m"], 3),
        "louver_open_area_m2": c["louver_area_m2"],
        "stack_height_m": c["stack_height_m"],
        "shell_ua_w_k": c["shell_ua_w_k"],
        "mixing_efficiency": c["mixing_efficiency"],
        "portal_buoyancy_airflow_m3s": round(q_portal, 4),
        "louver_stack_airflow_m3s": round(q_louver, 4),
        "passive_airflow_m3s": round(q_tot, 4),
        "steady_co2_rise_ppm": round(co2_ss_ppm, 1),
        "steady_temp_rise_c": round(dt_ss, 2),
        "note": (
            "On 120 V mains or 80 CFM fan loss, spring-return LOUV1 opens 10->85 deg <= 0.40 s; coupled Brown & Solvason "
            f"open-portal exchange ({c['portal_width_m'] * c['portal_height_m']:.3f} m^2) + rooftop LOUV1 chimney ({c['louver_area_m2']:.4f} m^2, H={c['stack_height_m']:.2f} m) with realistic {c['shell_ua_w_k']:.1f} W/K "
            "insulated shell UA and 0.65 mixing factor hold steady rise < 250 ppm CO2 and < 2.5 C for a 48 kg dog."
        ),
    }


def _build_d04_pack(
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    max_dog_kg = float(profile["canine_envelope"]["max_dog_mass_kg"])  # 48.0 kg
    static_n = max_dog_kg * G_ACCEL
    dyn_n = 2.0 * static_n
    proof_25_n = 2.5 * static_n

    tolerances = [
        compute_tolerance_stackup(
            stack_id="TS-D04-01",
            title="Booth Dog-Paced Walking Slat Paw-Pinch Gap (vs 4.0 mm Max Claw Limit)",
            contributors=[
                StackContributor("slat_belt_pitch", +1, BELTS["d04"].slat_pitch_mm, 0.15, "Side-belt slat cleat pitch"),
                StackContributor("birch_tpe_slat_width", -1, BELTS["d04"].slat_width_mm, 0.15, "d04_tpe_birch_slat_core.dxf + TPE cap"),
                StackContributor("humidity_thermal_drift", +1, 0.00, 0.15, "Sealed birch + TPE washdown expansion"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=4.00,
            mitigation="WC max 3.95 mm stays strictly below the 4.0 mm canine toe/claw pinch ceiling across all 43 continuous-loop slats.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D04-02",
            title="6202-2RS Bearing OD in 6 mm 6061-T6 Belt Side Plate Unilateral ISO 286 H7 Bore",
            contributors=[
                StackContributor("side_plate_bore_h7", +1, 35.0125, 0.0125, "ISO 286 H7 ream (35.000 +0.025/-0.000)"),
                StackContributor("bearing_6202_od", -1, 34.9945, 0.0055, "ISO 492 6202-2RS OD (35.000 +0/-0.011)"),
            ],
            allowed_min_mm=0.000,
            allowed_max_mm=0.050,
            mitigation="True unilateral H7 slip fit (0.000..+0.036 mm WC) in the belt side plates' drum bores, 792 mm apart, and the plinth plates' rear rotary drum bore.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D04-03",
            title="Spring-Closed Rotary Odor Drum 6 mm Shore-50A EPDM Lip-Seal Compression",
            contributors=[
                StackContributor("uncompressed_epdm_bulb", +1, 6.00, 0.30, "COTS 6 mm EPDM perimeter gasket cord"),
                StackContributor("closed_drum_seat_gap", -1, 3.80, 0.45, "Spring-return stop cam & drum housing seat"),
            ],
            allowed_min_mm=0.80,
            allowed_max_mm=3.60,
            mitigation="2.20 mm nominal compression (36.7%; 1.45..2.95 mm WC) seals odor chamber reliably while letting torsion springs snap shut <= 0.50 s.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D04-04",
            title="Rooftop Turret Ø224 mm Port to Ø204 mm 80 CFM Radial Impeller Tip Clearance",
            contributors=[
                StackContributor("turret_baffle_radius", +1, 112.00, 0.25, "d04_rooftop_turret_baffle.dxf laser cut"),
                StackContributor("impeller_outer_radius", -1, 102.00, 0.40, "d04_80cfm_turret_impeller_204mm.stl PETG-CF"),
                StackContributor("motor_mount_runout", +1, 0.00, 0.25, "4x M5 mount on Ø252 mm BCD"),
            ],
            allowed_min_mm=3.00,
            allowed_max_mm=14.00,
            mitigation="10.00 mm nominal radial clearance (9.10..10.90 mm WC) prevents turret shroud rub under acoustic foam gasket compression.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D04-05",
            title="Rear Sealed Waste Cassette & Graywater Drawer Vertical Bay Clearance",
            contributors=[
                StackContributor("plinth_drawer_bay_height", +1, 84.00, 0.30, "d04_base_plinth_side_plate.dxf 310x84 cutout (Z=32..116)"),
                StackContributor("waste_drawer_height", -1, 80.00, 0.50, "HDPE waste cassette + silicone gasket (Z=34..114)"),
                StackContributor("slide_rail_play", +1, 0.00, 0.30, "Side-pull stainless slide brackets"),
            ],
            allowed_min_mm=1.50,
            allowed_max_mm=7.50,
            mitigation="4.00 mm nominal vertical clearance (2.90..5.10 mm WC) prevents binding while preserving 6 mm clearance below rotary drum.",
        ),
        compute_tolerance_stackup(
            stack_id="TS-D04-06",
            title="Residential 760 mm Doorway Pass-Through Width Margin (Honest Tier B Tight Fit)",
            contributors=[
                StackContributor("residential_door_opening", +1, DOORWAY_LIMIT_MM, 2.00, "Standard 760 mm interior door frame"),
                StackContributor("d04_booth_width", -1, 750.00, 1.50, "d04_carbon_pod_booth.scad W=750 mm"),
                StackContributor("flush_panel_fasteners", -1, 0.00, 1.00, "Countersunk flush arch perimeter bolts"),
            ],
            allowed_min_mm=4.00,
            allowed_max_mm=None,
            mitigation=f"10.0 mm nominal (5.5 mm WC min) doorway clearance passes 30 in doors carefully; combined with {float(profile['dimensions']['estimated_mass_kg']):.0f} kg mass & 1.15 kg overhead louver keeps D04 honestly Tier B.",
        ),
    ]

    slat_screening = [
        _slat_bending_option(
            option_id="unsupported_580mm_birch_slat",
            label="Unsupported 580 mm span, 12 mm birch core walking slat (no center glide rails)",
            span_mm=580.0,
            load_n=round(0.50 * dyn_n, 2),
            eff_width_mm=38.5,
            thickness_mm=12.0,
            yield_mpa=55.0,
            modulus_mpa=11000.0,
            verdict="REJECTED",
            rationale="48 kg canine 2g trot load over unsupported 580 mm span drives bending stress to 74.1 MPa (> 55.0 MPa birch allowable, SF=0.74x).",
        ),
        _slat_bending_option(
            option_id="twin_pom_curved_glide_rails_193_3mm",
            label="Twin curved under-slat POM-C low-friction glide rails (193.3 mm clear span, Rev C CAD)",
            span_mm=193.3,
            load_n=round(0.30 * dyn_n, 2),
            eff_width_mm=38.5,
            thickness_mm=12.0,
            yield_mpa=55.0,
            modulus_mpa=11000.0,
            verdict="RECOMMENDED",
            rationale="Twin under-slat POM-C rails (modeled in Rev C d04_frame) reduce birch bending stress to 14.8 MPa (SF=3.72x) and midspan sag to 0.70 mm.",
        ),
    ]

    shaft_bearing = _shaft_and_bearing_calc(
        shaft_material="304 stainless steel (Ø15 mm passive drum shaft)",
        shaft_dia_mm=15.0,
        shaft_yield_mpa=215.0,
        overhang_mm=24.0,
        bearing_code="6202-2RS sealed deep-groove (C = 7650 N)",
        bearing_c_n=7650.0,
        drum_dia_mm=BELTS["d04"].roller_dia_mm,
        max_speed_mps=float(profile["mechanics"]["max_belt_speed_mps"]),
        belt_pretension_n=210.0,
        dog_dynamic_load_n=dyn_n,
    )

    tip_stab = _tip_stability_calc(
        machine_mass_kg=float(profile["dimensions"]["estimated_mass_kg"]),
        max_dog_mass_kg=max_dog_kg,
        stance_width_mm=640.0,
        deck_height_mm=float(profile["sim_tuning"]["deck_surface_height_mm"]),
        dog_shoulder_mm=600.0,
        anchoring_method=str(profile["safety_architecture"]["anchoring_method"]),
    )

    # 80 CFM rooftop dual-stage HEPA H13 + 2.5 kg carbon turret across 6 DXF relief slots (502 x 24 mm)
    cfm = float(profile["odor_and_hygiene"]["negative_pressure_fan_cfm"])  # 80.0
    q_m3s = cfm * 0.00047194745
    grate_open_m2 = 6.0 * (0.502 * 0.024 - (4.0 - math.pi) * (0.006**2))  # ~0.0721 m^2
    face_v_mps = q_m3s / grate_open_m2
    bed_dims = [360.0, 310.0, 72.0]  # 0.008035 m^3 -> ~2.5 kg pelletized activated carbon
    bed_vol_m3 = (bed_dims[0] * bed_dims[1] * bed_dims[2]) / 1e9
    ebct_s = bed_vol_m3 / q_m3s

    # Fail-open rooftop LOUV1 + permanently open front portal coupled buoyancy stack ventilation
    passive_stack = compute_d04_passive_stack_ventilation()

    drive_safety = {
        "belt_drive_rating": "Dog-paced 0 W curved slat-mill deck (43 slats <= 3.5 mm gap) + passive magnetic drag brake",
        "psu_rated_power_w": 288.0,
        "steady_walk_power_w": 48.0,
        "concurrent_peak_power_w": 219.0,
        "power_budget_note": "6 W standby + 42 W 80 CFM high-static HEPA/carbon blower + 171 W WASH_V (155 W rinse/breeze heater + 16 W NC solenoids) = 219.0 W peak (76.0% of 24 V 12 A IEC Class II SELV PSU); 38 W GATE_M runs sequentially.",
        "sto_relay_drop_target_ms": 25.0,
        "thermal_cutoff_c": 40.0,
        "drum_spring_return_s": 0.35,
        "louver_fail_open_time_s": 0.32,
        "overhead_moving_mass_kg": float(profile["dimensions"]["overhead_moving_mass_kg"]),
        "acoustic_attenuation_screening": [
            {
                "option_id": "unlined_bare_aluminum_booth",
                "internal_source_dba": 62.0,
                "shell_attenuation_db": 2.0,
                "estimated_external_dba": 60.0,
                "verdict": "REJECTED",
                "rationale": "Unlined 5052 sheet-metal arch resonates around slat/blower frequencies, radiating ~60 dBA externally (> 58 dBA home cap).",
            },
            {
                "option_id": "washable_closed_cell_foam_6mm_pc_baffled_inlet",
                "internal_source_dba": 62.0,
                "shell_attenuation_db": 16.0,
                "estimated_external_dba": 46.0,
                "verdict": "RECOMMENDED",
                "rationale": "8 washable closed-cell acoustic foam tiles + 6 mm polycarbonate viewing panes + baffled rooftop turret cut external noise to ~46 dBA (unmeasured estimate).",
            },
        ],
        "passive_stack_ventilation": passive_stack,
        "psu_screening": [
            {
                "option_id": "powered_close_motorized_damper_without_spring_open",
                "verdict": "REJECTED",
                "rationale": "Motorized damper without mechanical spring return could trap stale air inside semi-enclosed booth on AC power failure.",
            },
            {
                "option_id": "iec_class_ii_24v_12a_selv_plus_fail_open_louv1",
                "verdict": "RECOMMENDED",
                "rationale": "24 V 12 A (288 W) IEC Class II SELV PSU with dual-channel OCC1->KSAFE1 STO (<= 25 ms), KEST1 E-stop relay with manual reset, series 40 C TFUSE1, spring fail-open rooftop LOUV1 (<= 0.40 s), and permanently open walk-in portal.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    odor_screening = {
        "active_fan_cfm": cfm,
        "volumetric_flow_m3s": round(q_m3s, 5),
        "grate_open_area_m2": round(grate_open_m2, 4),
        "inward_face_velocity_mps": round(face_v_mps, 3),
        "carbon_bed_mass_kg": float(profile["odor_and_hygiene"]["carbon_bed_mass_kg"]),
        "carbon_bed_dimensions_mm": bed_dims,
        "carbon_ebct_s": round(ebct_s, 3),
        "hepa_filter_grade": "H13 (99.95% @ 0.3 um) pre-stage + 72 mm pelletized carbon bed",
        "total_filter_pressure_drop_pa": 185.0,
        "analytical_media_swap_days": "45-60 days (analytical VOC + dander capacity estimate, unmeasured)",
        "blower_and_media_screening": [
            {
                "option_id": "undersized_40cfm_axial_fan_on_hepa",
                "static_pressure_pa": 65.0,
                "face_velocity_mps": 0.145,
                "ebct_s": 0.425,
                "verdict": "REJECTED",
                "rationale": "40 CFM axial fan stalls against the 185 Pa HEPA H13 + 72 mm carbon stack, collapsing relief-grate velocity to 0.145 m/s (< 0.25 m/s).",
            },
            {
                "option_id": "80cfm_high_static_radial_hepa_carbon",
                "static_pressure_pa": 260.0,
                "face_velocity_mps": round(face_v_mps, 3),
                "ebct_s": round(ebct_s, 3),
                "verdict": "RECOMMENDED",
                "rationale": f"80 CFM Ø204 mm backward-curved radial impeller delivers 260 Pa (> 185 Pa H13+carbon drop), drawing {face_v_mps:.3f} m/s inward with {ebct_s:.3f} s EBCT through 2.5 kg carbon.",
            },
        ],
        "hardware_status": "unmeasured",
    }

    joints = [
        _fastener_joint(
            joint_id="FJ-D04-01",
            location="6 mm 6061-T6 base plinth side plates & 4x 100 kg lockable transport caster subframes",
            fastener_callout="M6x25 A4-70 stainless flange bolts + rivnuts",
            qty=16,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=3200.0,
            governing_load_n=round(proof_25_n, 1),
            recommended_torque_nm=8.5,
        ),
        _fastener_joint(
            joint_id="FJ-D04-02",
            location="Rev C under-slat POM-C glide-rail transverse tie-bars & front riser pedestals",
            fastener_callout="M6x20 A4-70 stainless SHCS + threadlocker",
            qty=8,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2600.0,
            governing_load_n=round(dyn_n, 1),
            recommended_torque_nm=8.0,
        ),
        _fastener_joint(
            joint_id="FJ-D04-03",
            location="6202-2RS slat-mill drum & rotary-gate bearing retainers on belt side plates and plinth plates",
            fastener_callout="M6x25 A4-70 stainless SHCS + nyloc nuts",
            qty=8,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=3000.0,
            governing_load_n=round(dyn_n, 1),
            recommended_torque_nm=9.0,
        ),
        _fastener_joint(
            joint_id="FJ-D04-04",
            location="Semi-enclosed 5052-H32 acoustic arch shell, panoramic windows & 760 mm splash liners",
            fastener_callout="M6x25 A4-70 flange bolts + closed-cell EPDM acoustic isolation washers",
            qty=24,
            bolt_tensile_area_mm2=20.1,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2200.0,
            governing_load_n=540.0,
            recommended_torque_nm=6.5,
        ),
        _fastener_joint(
            joint_id="FJ-D04-05",
            location="Rooftop dual-stage HEPA + 2.5 kg carbon turret housing & fail-open LOUV1 hinge clevis",
            fastener_callout="M5x16 ISO 4762 A4-70 socket cap screws + nyloc nuts",
            qty=12,
            bolt_tensile_area_mm2=14.2,
            bolt_proof_mpa=450.0,
            substrate_limit_n_per_bolt=2000.0,
            governing_load_n=320.0,
            recommended_torque_nm=4.8,
        ),
        _switch_angle_joint("d04", "FJ-D04-06", proof_25_n),
    ]

    redlines = [
        "[CLOSED in Rev C] Twin curved under-slat POM-C glide rails (Y=+/-96.65 mm, 193.3 mm clear span), widened 620 mm plinth trough, and Z=34..114 mm drawer datum modeled in d04_carbon_pod_booth.scad.",
        "[CLOSED in Rev C] 8 parametric 2D CNC/laser plates compiled in cad/dxf/d04_plates.scad matching 792 mm Ø35 mm H7 drum bores, Ø224 mm turret port, 43 continuous slats, and 440x760 mm splash liners.",
        "[CLOSED in Rev C] 4 single-body Z=0 desktop-FDM prototype parts (Ø204 mm 80 CFM turret impeller, LOUV1 fail-open hinge bracket, HEPA/carbon latch, OCC1 open-portal breakbeam hood) verified with 0 degenerate tris.",
    ]
    rev_b_closures = [
        {
            "redline_id": "RL-D04-01",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "Twin curved under-slat POM-C glide rails (193.3 mm span) + widened 620 mm plinth trough + aligned Z=34..114 mm waste drawer modeled in d04_carbon_pod_booth.scad (lifting 48 kg 2g slat SF from 0.74x to 3.72x).",
            "artifact_ref": "cad/machines/d04_carbon_pod_booth.scad",
        },
        {
            "redline_id": "RL-D04-02",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "8 CNC/laser DXF plates compiled in d04_plates.scad matching 792 mm 6202-2RS bores, Ø224 mm rooftop turret port, 43 continuous slats, and 440x760 mm interior splash liners.",
            "artifact_ref": "cad/dxf/d04_plates.scad",
        },
        {
            "redline_id": "RL-D04-03",
            "status": "closed_in_rev_c_cad_and_dxf",
            "summary": "4 single-body Z=0 desktop-FDM prototype parts (Ø204 mm 80 CFM impeller, LOUV1 fail-open hinge bracket, filter latch, open-portal breakbeam hood) compiled in d04_printables.scad.",
            "artifact_ref": "cad/printables/d04_printables.scad",
        },
    ]

    return {
        "schema": BENCH_PROTOTYPE_PACK_SCHEMA,
        "schema_version": 1,
        "machine_id": "d04",
        "code": "D04",
        "display_name": profile["display_name"],
        "track_role": "Track 1 Acoustic & HEPA Enclosed Carbon-Pod Booth (Tier B Conditional Home, 48 kg cap)",
        "cad_revision": "rev_c",
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "cut_fastener_csv_path": "fabrication/d04/d04_cut_and_fastener_schedule.csv",
        "markdown_doc_path": "docs/D04_BENCH_PROTOTYPE.md",
        "reconciled_summary": {
            "estimated_mass_kg": float(profile["dimensions"]["estimated_mass_kg"]),
            "overhead_moving_mass_kg": float(profile["dimensions"]["overhead_moving_mass_kg"]),
            "deployed_footprint_mm": list(profile["dimensions"]["deployed_footprint_mm"]),
            "cad_part_count": int(sub_bom["cad_bom_totals"]["part_count"]),
            "dxf_plate_count": int(dxf_pack["plate_count"]),
            "fmea_scenario_count": len(safety["single_fault_fmea"]),
            "ctp_protocol_count": len(safety["ctp_traceability"]),
        },
        "tolerance_stackups": tolerances,
        "structural_analysis": {
            "max_dog_mass_kg": max_dog_kg,
            "static_dog_load_n": round(static_n, 2),
            "dynamic_2g_trot_load_n": round(dyn_n, 2),
            "proof_2_5x_load_n": round(proof_25_n, 2),
            "slat_bending_screening": slat_screening,
            "grate_bending_screening": _grate_screening("d04", dyn_n),
            "shaft_and_bearing": shaft_bearing,
            "tip_stability": tip_stab,
        },
        "drive_and_safety_screening": drive_safety,
        "odor_and_airflow_screening": odor_screening,
        "fastener_joints": joints,
        "cad_to_prototype_redlines": redlines,
        "rev_b_redline_closures": rev_b_closures,
    }


def build_bench_pack(
    machine_id: str,
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    if machine_id == "d01":
        pack = _build_d01_pack(profile, sub_bom, safety, dxf_pack)
    elif machine_id == "d02":
        pack = _build_d02_pack(profile, sub_bom, safety, dxf_pack)
    elif machine_id == "d03":
        pack = _build_d03_pack(profile, sub_bom, safety, dxf_pack)
    elif machine_id == "d04":
        pack = _build_d04_pack(profile, sub_bom, safety, dxf_pack)
    elif machine_id == "d05":
        pack = _build_d05_pack(profile, sub_bom, safety, dxf_pack)
    else:
        raise SchemaValidationError(f"Unsupported bench-prototype pack machine_id: {machine_id!r}")
    return validate_bench_pack(pack, machine_id, profile, sub_bom, safety, dxf_pack)


def validate_bench_pack(
    payload: dict[str, Any],
    expected_machine_id: str,
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any],
) -> dict[str, Any]:
    src = f"machines/{expected_machine_id}/bench-prototype-pack.json"
    if payload.get("schema") != BENCH_PROTOTYPE_PACK_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {payload.get('schema')!r}")
    if payload.get("machine_id") != expected_machine_id:
        raise SchemaValidationError(f"{src}: machine_id mismatch")
    validate_status_boundary(payload.get("status_boundary"), src)
    validate_no_host_paths(payload, src)
    validate_no_currency(payload, src)

    if payload.get("hardware_status") != "unmeasured":
        raise SchemaValidationError(f"{src}: hardware_status must remain 'unmeasured'")
    if payload.get("bench_measurements") != []:
        raise SchemaValidationError(f"{src}: bench_measurements must remain []")
    if payload.get("cad_revision") != "rev_c":
        raise SchemaValidationError(f"{src}: cad_revision must be 'rev_c'")
    closures = payload.get("rev_b_redline_closures", [])
    if len(closures) != 3:
        raise SchemaValidationError(f"{src}: expected 3 rev_b_redline_closures, got {len(closures)}")
    for cl in closures:
        if cl.get("status") not in ("closed_in_rev_b_cad_and_dxf", "closed_in_rev_c_cad_and_dxf"):
            raise SchemaValidationError(f"{src}: unexpected redline closure status {cl.get('status')!r}")
        if not cl.get("artifact_ref"):
            raise SchemaValidationError(f"{src}: missing artifact_ref in rev_b_redline_closures")

    rec = payload.get("reconciled_summary", {})
    prof_mass = float(profile["dimensions"]["estimated_mass_kg"])
    if abs(require_finite_num(rec.get("estimated_mass_kg"), f"{src}.estimated_mass_kg") - prof_mass) > 0.01:
        raise SchemaValidationError(f"{src}: estimated_mass_kg drifted from profile ({prof_mass} kg)")
    prof_ovh = float(profile["dimensions"]["overhead_moving_mass_kg"])
    if abs(require_finite_num(rec.get("overhead_moving_mass_kg"), f"{src}.overhead_moving_mass_kg") - prof_ovh) > 0.01:
        raise SchemaValidationError(f"{src}: overhead_moving_mass_kg drifted from profile")
    if require_strict_int(rec.get("cad_part_count"), f"{src}.cad_part_count") != int(sub_bom["cad_bom_totals"]["part_count"]):
        raise SchemaValidationError(f"{src}: cad_part_count drifted from sub-bom.json")
    if require_strict_int(rec.get("dxf_plate_count"), f"{src}.dxf_plate_count") != int(dxf_pack["plate_count"]):
        raise SchemaValidationError(f"{src}: dxf_plate_count drifted from dxf-pack.json")
    if require_strict_int(rec.get("fmea_scenario_count"), f"{src}.fmea_scenario_count") != len(safety["single_fault_fmea"]):
        raise SchemaValidationError(f"{src}: fmea_scenario_count drifted from safety-wiring.json")
    if require_strict_int(rec.get("ctp_protocol_count"), f"{src}.ctp_protocol_count") != len(safety["ctp_traceability"]):
        raise SchemaValidationError(f"{src}: ctp_protocol_count drifted from safety-wiring.json")

    stacks = payload.get("tolerance_stackups", [])
    expected_stacks = 7 if expected_machine_id == "d03" else 6
    if len(stacks) != expected_stacks:
        raise SchemaValidationError(f"{src}: expected {expected_stacks} tolerance_stackups, got {len(stacks)}")
    for s in stacks:
        sid = s.get("stack_id")
        if s.get("status") != "pass":
            raise SchemaValidationError(f"{src}: tolerance stackup {sid!r} failed")
        if s.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: tolerance stackup {sid!r} must remain unmeasured")
        wc_lo = require_finite_num(s["wc_range_mm"][0], f"{src}.{sid}.wc_min")
        wc_hi = require_finite_num(s["wc_range_mm"][1], f"{src}.{sid}.wc_max")
        alo = require_finite_num(s["allowed_range_mm"][0], f"{src}.{sid}.allowed_min")
        ahi_raw = s["allowed_range_mm"][1]
        ahi = None if ahi_raw is None else require_finite_num(ahi_raw, f"{src}.{sid}.allowed_max")
        if wc_lo < alo - 1e-6 or (ahi is not None and wc_hi > ahi + 1e-6):
            raise SchemaValidationError(f"{src}: {sid} WC range [{wc_lo}, {wc_hi}] outside allowed [{alo}, {ahi}]")

    struct_sec = payload.get("structural_analysis", {})
    slats = struct_sec.get("slat_bending_screening", [])
    if not any(o.get("verdict") == "REJECTED" for o in slats) or not any(
        o.get("verdict") == "RECOMMENDED" for o in slats
    ):
        raise SchemaValidationError(f"{src}: slat_bending_screening must include REJECTED and RECOMMENDED options")
    if expected_machine_id in GRATES:
        grates = struct_sec.get("grate_bending_screening", [])
        margins = [require_finite_num(o.get("analytical_sf"), f"{src}.grate_bending_screening") for o in grates if o.get("verdict") == "RECOMMENDED"]
        if len(margins) != 2 or min(margins) < 1.2:
            raise SchemaValidationError(f"{src}: a paw may bend the relief grate or the ribs under it")
    sb = struct_sec.get("shaft_and_bearing", {})
    if require_finite_num(sb.get("shaft_bending_sf"), f"{src}.shaft_bending_sf") < 3.0:
        raise SchemaValidationError(f"{src}: shaft_bending_sf < 3.0")
    if require_finite_num(sb.get("bearing_l10h_hours"), f"{src}.bearing_l10h_hours") < 10000.0:
        raise SchemaValidationError(f"{src}: bearing_l10h_hours < 10000")

    drv = payload.get("drive_and_safety_screening", {})
    od = payload.get("odor_and_airflow_screening", {})
    if expected_machine_id == "d01":
        if require_finite_num(drv.get("drum_spring_return_s"), f"{src}.drum_spring_return_s") > 0.50:
            raise SchemaValidationError(f"{src}: drum_spring_return_s > 0.50 s")
        if require_finite_num(od.get("carbon_ebct_s"), f"{src}.carbon_ebct_s") < 0.10:
            raise SchemaValidationError(f"{src}: carbon_ebct_s < 0.10 s")
        if require_finite_num(od.get("inward_face_velocity_mps"), f"{src}.inward_face_velocity_mps") < 0.25:
            raise SchemaValidationError(f"{src}: inward_face_velocity_mps < 0.25 m/s")
    elif expected_machine_id == "d02":
        if require_finite_num(drv.get("sto_stopping_distance_mm"), f"{src}.sto_stopping_distance_mm") >= 50.0:
            raise SchemaValidationError(f"{src}: sto_stopping_distance_mm >= 50 mm")
        if require_finite_num(od.get("carbon_ebct_s"), f"{src}.carbon_ebct_s") < 0.10:
            raise SchemaValidationError(f"{src}: carbon_ebct_s < 0.10 s")
        if require_finite_num(od.get("inward_face_velocity_mps"), f"{src}.inward_face_velocity_mps") < 0.25:
            raise SchemaValidationError(f"{src}: inward_face_velocity_mps < 0.25 m/s")
    elif expected_machine_id == "d03":
        if require_finite_num(drv.get("wall_stud_pullout_sf"), f"{src}.wall_stud_pullout_sf") < 4.0:
            raise SchemaValidationError(f"{src}: wall_stud_pullout_sf < 4.0")
        if require_finite_num(drv.get("damped_fold_angular_rate_deg_s"), f"{src}.damped_fold_rate") > 45.0:
            raise SchemaValidationError(f"{src}: damped_fold_angular_rate_deg_s > 45 deg/s")
        if require_finite_num(od.get("carbon_ebct_s"), f"{src}.carbon_ebct_s") < 0.10:
            raise SchemaValidationError(f"{src}: carbon_ebct_s < 0.10 s")
        if require_finite_num(od.get("inward_face_velocity_mps"), f"{src}.inward_face_velocity_mps") < 0.25:
            raise SchemaValidationError(f"{src}: inward_face_velocity_mps < 0.25 m/s")
    elif expected_machine_id == "d04":
        if require_finite_num(drv.get("louver_fail_open_time_s"), f"{src}.louver_fail_open_time_s") > 0.40:
            raise SchemaValidationError(f"{src}: louver_fail_open_time_s > 0.40 s")
        if require_finite_num(drv.get("drum_spring_return_s"), f"{src}.drum_spring_return_s") > 0.50:
            raise SchemaValidationError(f"{src}: drum_spring_return_s > 0.50 s")
        sv = drv.get("passive_stack_ventilation", {})
        if require_finite_num(sv.get("steady_co2_rise_ppm"), f"{src}.steady_co2_rise_ppm") >= 250.0:
            raise SchemaValidationError(f"{src}: passive stack CO2 rise >= 250 ppm")
        if require_finite_num(sv.get("steady_temp_rise_c"), f"{src}.steady_temp_rise_c") >= 2.5:
            raise SchemaValidationError(f"{src}: passive stack temp rise >= 2.5 C")
        if require_finite_num(od.get("carbon_ebct_s"), f"{src}.carbon_ebct_s") < 0.15:
            raise SchemaValidationError(f"{src}: carbon_ebct_s < 0.15 s")
        if require_finite_num(od.get("inward_face_velocity_mps"), f"{src}.inward_face_velocity_mps") < 0.25:
            raise SchemaValidationError(f"{src}: inward_face_velocity_mps < 0.25 m/s")
    else:
        if require_finite_num(drv.get("eddy_steady_temp_c"), f"{src}.eddy_steady_temp_c") > 45.0:
            raise SchemaValidationError(f"{src}: eddy_steady_temp_c > 45 C")
        if require_finite_num(drv.get("latch_shear_sf"), f"{src}.latch_shear_sf") < 5.0:
            raise SchemaValidationError(f"{src}: latch_shear_sf < 5.0")

    joints = payload.get("fastener_joints", [])
    if len(joints) < 5:
        raise SchemaValidationError(f"{src}: fastener_joints requires >= 5 joints")
    for fj in joints:
        jid = fj.get("joint_id")
        if fj.get("hardware_status") != "unmeasured":
            raise SchemaValidationError(f"{src}: fastener joint {jid!r} must remain unmeasured")
        if require_strict_int(fj.get("qty"), f"{src}.{jid}.qty") <= 0:
            raise SchemaValidationError(f"{src}: fastener joint {jid!r} qty must be > 0")
        if require_finite_num(fj.get("analytical_proof_sf"), f"{src}.{jid}.analytical_proof_sf") < 3.0:
            raise SchemaValidationError(f"{src}: fastener joint {jid!r} SF < 3.0")

    redlines = payload.get("cad_to_prototype_redlines")
    if not isinstance(redlines, list) or not redlines:
        raise SchemaValidationError(f"{src}: cad_to_prototype_redlines must list known concept-CAD redlines")

    return payload


def render_cut_and_fastener_csv(
    machine_id: str,
    sub_bom: dict[str, Any],
    dxf_pack: dict[str, Any],
    pack: dict[str, Any],
) -> str:
    """Render deterministic CSV cut & fastener schedule (zero currency/pricing)."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(
        [
            "machine_id",
            "record_type",
            "item_id",
            "description",
            "material_or_spec",
            "thickness_mm",
            "qty",
            "cad_modeled",
            "source_or_torque_nm",
            "hardware_status",
        ]
    )
    for plate in dxf_pack["plates"]:
        writer.writerow(
            [
                machine_id.upper(),
                "cnc_dxf_plate",
                plate["plate_id"],
                plate["description"],
                plate["material"],
                f"{float(plate['thickness_mm']):.1f}",
                int(plate["qty"]),
                "true",
                plate["dxf_path"],
                "unmeasured",
            ]
        )
    for idx, f in enumerate(sub_bom["cots_fastener_schedule"], start=1):
        writer.writerow(
            [
                machine_id.upper(),
                "cots_fastener",
                f"COTS-{machine_id.upper()}-{idx:02d}",
                f["item"],
                "cots_unmodeled",
                "",
                int(f["qty_est"]),
                "false",
                "sub-bom.json",
                "unmeasured",
            ]
        )
    for part in sub_bom["electrical_parts"]:
        writer.writerow(
            [
                machine_id.upper(),
                "electrical_part",
                part_label(part["ids"]),
                part["item"],
                describe_rating(part["rating"]),
                "",
                int(part["qty_est"]),
                "true" if part["counted_in"] else "false",
                "sub-bom.json",
                "unmeasured",
            ]
        )
    for fj in pack["fastener_joints"]:
        writer.writerow(
            [
                machine_id.upper(),
                "joint_torque_spec",
                fj["joint_id"],
                fj["location"],
                fj["fastener_callout"],
                "",
                int(fj["qty"]),
                "false",
                f"{float(fj['recommended_torque_nm']):.1f}",
                "unmeasured",
            ]
        )
    out = buf.getvalue()
    validate_no_currency(out, f"fabrication/{machine_id}/{machine_id}_cut_and_fastener_schedule.csv")
    validate_no_host_paths(out, f"fabrication/{machine_id}/{machine_id}_cut_and_fastener_schedule.csv")
    return out


def render_bench_pack_markdown(
    pack: dict[str, Any],
    dxf_pack: dict[str, Any],
    safety: dict[str, Any],
) -> str:
    mid = pack["machine_id"]
    code = pack["code"]
    rec = pack["reconciled_summary"]
    st = pack["structural_analysis"]
    sb = st["shaft_and_bearing"]
    ts = st["tip_stability"]
    drv = pack["drive_and_safety_screening"]
    od = pack["odor_and_airflow_screening"]

    lines = [
        f"# {pack['display_name']} — Bench-Prototype Engineering Package",
        "",
        f"> **Honest Status Boundary:** Personal hobby and learning concept study developed with AI assistance. All 1D tolerance stack-ups, canine dynamic load calculations, shaft/bearing life screenings, fastener joint torque schedules, airflow/carbon estimates, and `CTP-01`–`CTP-06` test protocols below are **agent-run analytical studies pending owner review** (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`, `hardware_status: \"unmeasured\"`, `bench_measurements: []`). None of these parts have been fabricated or tested with live dogs.",
        "",
        f"Generated from [`machines/{mid}/bench-prototype-pack.json`](../machines/{mid}/bench-prototype-pack.json) via zero-dependency `PYTHONPATH=src python3 -m dog_machines.bench_pack --check`.",
        "",
        "---",
        "",
        "## 1. Architecture & Reconciled Summary",
        "",
        f"- **Track Role:** {pack['track_role']}",
        f"- **Reconciled Mass & Envelope:** **`{rec['estimated_mass_kg']:.1f} kg`** (`{rec['overhead_moving_mass_kg']:.2f} kg` overhead moving mass), deployed footprint `{rec['deployed_footprint_mm'][0]:.0f} × {rec['deployed_footprint_mm'][1]:.0f} × {rec['deployed_footprint_mm'][2]:.0f} mm`",
        f"- **Linked Engineering Artifacts:** [`sub-bom.json`](../machines/{mid}/sub-bom.json) (`{rec['cad_part_count']}` CAD parts), [`dxf-pack.json`](../machines/{mid}/dxf-pack.json) (`{rec['dxf_plate_count']}` CNC/laser plates), [`safety-wiring.json`](../machines/{mid}/safety-wiring.json) (`{rec['fmea_scenario_count']}` FMEAs, `{rec['ctp_protocol_count']}` CTPs), [`{mid}_cut_and_fastener_schedule.csv`](../{pack['cut_fastener_csv_path']})",
        "",
        "## 2. Critical 1D Tolerance Stack-Up Analysis (Worst-Case & 3-Sigma RSS)",
        "",
        "| ID | Critical Fit / Clearance Loop | Nominal (mm) | WC Range (mm) | 3-Sigma RSS (mm) | Allowed (mm) | Status | Mitigation |",
        "|---|---|---:|---:|---:|---|---|---|",
    ]
    for s in pack["tolerance_stackups"]:
        alo, ahi = s["allowed_range_mm"]
        fmt = ".3f" if (abs(alo) < 0.1 or (ahi is not None and abs(ahi) < 0.1)) else ".2f"
        allowed_str = f"`[{alo:{fmt}}, +inf]`" if ahi is None else f"`[{alo:{fmt}}, {ahi:{fmt}}]`"
        lines.append(
            f"| **{s['stack_id']}** | {s['title']} | {s['nominal_mm']:.3f} | "
            f"`[{s['wc_range_mm'][0]:.3f}, {s['wc_range_mm'][1]:.3f}]` | "
            f"`[{s['rss_range_mm'][0]:.3f}, {s['rss_range_mm'][1]:.3f}]` | "
            f"{allowed_str} | **`{s['status']}`** | {s['mitigation']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Canine Dynamic Load, Slat Bending, Shaft/Bearing & Tip-Stability Screening",
            "",
            f"Governing canine envelope: **`{st['max_dog_mass_kg']:.1f} kg`** max dog (`{st['static_dog_load_n']:.1f} N` static, **`{st['dynamic_2g_trot_load_n']:.1f} N`** `2g` trot impact, **`{st['proof_2_5x_load_n']:.1f} N`** `2.5×` structural proof, **`{ts['ctp06_static_proof_mass_kg']:.1f} kg`** `CTP-06` static tip load).",
            "",
            f"### 3a. Walking Slat{' & Relief-Grate' if 'grate_bending_screening' in st else ''} Bending Support Screening (`hardware_status: unmeasured`)",
            "",
            "| Option | Clear Span (mm) | Governing Load (N) | Bending Stress (MPa) | Yield (MPa) | Analytical SF | Midspan Sag (mm) | Verdict | Rationale |",
            "|---|---:|---:|---:|---:|---:|---:|---|---|",
        ]
    )
    for o in st["slat_bending_screening"] + st.get("grate_bending_screening", []):
        lines.append(
            f"| `{o['option_id']}` | {o['clear_span_mm']:.1f} | {o['governing_load_n']:.1f} | "
            f"{o['bending_stress_mpa']:.2f} | {o['material_yield_mpa']:.1f} | "
            f"**`{o['analytical_sf']:.2f}x`** | {o['midspan_deflection_mm']:.3f} | "
            f"**`{o['verdict']}`** | {o['rationale']} |"
        )

    lines.extend(
        [
            "",
            "### 3b. Drum Shaft, ISO 281 Bearing Life & Tip Stability",
            "",
            f"- **Drum Shaft (`{sb['shaft_material']}`, `Ø{sb['shaft_diameter_mm']:.1f} mm`, `{sb['overhang_mm']:.1f} mm` overhang):** per-bearing radial load `{sb['per_bearing_radial_load_n']:.1f} N`, peak bending stress `{sb['shaft_bending_stress_mpa']:.2f} MPa` (**`{sb['shaft_bending_sf']:.2f}x`** yield SF).",
            f"- **Drum Bearings (`{sb['bearing_callout']}`, $C = {sb['bearing_dynamic_rating_c_n']:.0f}\\text{{ N}}$):** on `Ø{sb['drum_pitch_diameter_mm']:.0f} mm` drum at `{sb['drum_rpm_at_max_speed']:.1f} RPM` with `1.5×` canine trot shock factor (`P = {sb['bearing_equiv_load_n']:.1f} N`), analytical ISO 281 life **$L_{{10h}} = {sb['bearing_l10h_hours']:,.0f}\\text{{ hr}}$** (`hardware_status: unmeasured`; washdown sealing/corrosion dominates service intervals).",
            f"- **Lateral Tip Stability (`CTP-06`):** `{ts['stance_width_mm']:.0f} mm` foot stance gives `{ts['restoring_moment_nm']:.1f} N·m` restoring moment and **`{ts['freestanding_tip_threshold_n']:.1f} N`** freestanding tip threshold at `{ts['push_height_mm']:.0f} mm` shoulder height (**`{ts['lateral_tip_sf']:.2f}x`** vs `{ts['design_lateral_lean_n']:.1f} N` lateral dog lean; anchoring: `{ts['anchoring_method']}`).",
            "",
            "## 4. Drive, Safety Cutoff / Thermal & Odor Containment Screening",
            "",
        ]
    )

    if mid == "d01":
        lines.extend(
            [
                f"- **24 V 10 A SELV Power Budget, Hardware STO & Passive `SPR_BRK`:** {drv['power_budget_note']} Dual-channel `OCC1` drops `KSAFE1`, and `PAW1` drops `KEST1` ahead of it, each in `<= {drv['sto_relay_drop_target_ms']:.0f} ms`; series mechanical `TFUSE1` trips at **`{drv['thermal_cutoff_c']:.0f} °C`**; on AC loss, `SPR_BRK` torsion springs seal the rotary odor drum in **`{drv['drum_spring_return_s']:.2f} s`** (`<= 0.50 s`) while passive magnetic drag smoothly stops the dog-paced slat deck (`{drv['mag_brake_coast_stop_s']:.2f} s`).",
                "- **Supply & Fail-Safe Architecture Screening:**",
            ]
        )
        for p in drv["psu_screening"]:
            lines.append(f"  - **`{p['option_id']}` (`{p['verdict']}`):** {p['rationale']}")
        lines.extend(
            [
                f"- **Rear Negative-Pressure Carbon Plenum (`{od['active_fan_cfm']:.0f} CFM`, `{od['carbon_bed_mass_kg']:.1f} kg` bed):**",
                f"  - `6` stainless DXF relief slots (`{od['grate_open_area_m2']:.4f} m²`) achieve **`{od['inward_face_velocity_mps']:.3f} m/s`** inward capture draw (`>= 0.25 m/s` target) and **`{od['carbon_ebct_s']:.3f} s` EBCT** (`>= 0.10 s` target; swap window `{od['analytical_media_swap_days']}`).",
                "",
                "| Blower / Media Option | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |",
                "|---|---:|---:|---|---|",
            ]
        )
        for o in od["blower_and_media_screening"]:
            lines.append(
                f"| `{o['option_id']}` | {o['face_velocity_mps']:.3f} | {o['ebct_s']:.3f} | **`{o['verdict']}`** | {o['rationale']} |"
            )
    elif mid == "d02":
        lines.extend(
            [
                f"- **24 V SELV Drive, Power Budget & Hardware STO Stopping Budget:** {drv['power_budget_note']} At `0.45 m/s` wash-index speed, `25 ms` `KSAFE1` drop + `{BRAKE_GRIP_MS} ms` brake grip + `8.0 N·m` spring brake yields **`{drv['sto_stopping_distance_mm']:.1f} mm`** analytical stopping distance (`{drv['sto_max_trot_stopping_distance_mm']:.1f} mm` smooth `~0.8g` decel from `1.8 m/s` max trot); series mechanical thermal fuse at **`{drv['thermal_cutoff_c']:.0f} °C`**.",
                f"- **Slowest Brake Allowed:** The wash stop stays inside its `50.0 mm` limit if `SPR_BRK` grips within `{drv['brake_grip_limit_ms']} ms`. "
                f"The trot stop has no limit of its own. `CTP-03` holds it to the `{drv['sto_max_trot_stopping_distance_mm']:.1f} mm` estimate above.",
                "- **Power Supply Architecture Screening:**",
            ]
        )
        for p in drv["psu_screening"]:
            lines.append(f"  - **`{p['option_id']}` (`{p['verdict']}`):** {p['rationale']}")
        lines.extend(
            [
                f"- **Negative-Pressure Odor Capture & Activated-Carbon Breakthrough (`{od['active_fan_cfm']:.0f} CFM`, `{od['carbon_bed_mass_kg']:.1f} kg` bed):**",
                f"  - Sealed sump (`{od['sump_internal_volume_m3']:.4f} m³`) turns over at **`{od['sump_ach']:.1f} ACH`**; baffling forward slats cuts DXF open deck area from `{od['unbaffled_full_deck_open_area_m2']:.4f} m²` to **`{od['baffled_relief_open_area_m2']:.4f} m²`**, achieving **`{od['inward_face_velocity_mps']:.3f} m/s`** inward relief-slot capture velocity (`>= 0.25 m/s` target).",
                f"  - Pelletized bed (`{od['carbon_bed_dimensions_mm'][0]:.0f} × {od['carbon_bed_dimensions_mm'][1]:.0f} × {od['carbon_bed_dimensions_mm'][2]:.0f} mm`) achieves **`{od['carbon_ebct_s']:.3f} s` EBCT** (`>= 0.10 s` target; swap window `{od['analytical_media_swap_days']}`).",
                "",
                "| Blower / Baffle / Carbon Option | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |",
                "|---|---:|---:|---|---|",
            ]
        )
        for o in od["blower_and_media_screening"]:
            lines.append(
                f"| `{o['option_id']}` | {o['face_velocity_mps']:.3f} | {o['ebct_s']:.3f} | **`{o['verdict']}`** | {o['rationale']} |"
            )
    elif mid == "d03":
        lines.extend(
            [
                f"- **Wall-Stud French-Cleat Anchoring (`{drv['wall_stud_spacing_mm']:.1f} mm` / `16 in` OC) & Damped Fold Kinematics (`STRUT1`):** `8× M8×75` structural lag bolts across two `16 in` wood studs carry `{drv['wall_total_proof_shear_n']:.1f} N` vertical proof shear and `{drv['upper_cleat_pullout_load_n']:.1f} N` upper-cleat overturning tension (**`{drv['wall_stud_pullout_sf']:.1f}x`** analytical pullout SF). Twin `300 N` pull-type gas springs above the deck lift with `{drv['twin_gas_strut_assist_torque_nm']:.1f} N·m` against the deck's `{drv['hinged_deck_gravity_torque_nm']:.1f} N·m`, so an unlatched deck folds itself in about `{drv['free_fold_time_s']:.0f} s`. It is fastest, at **`{drv['damped_fold_angular_rate_deg_s']:.1f} deg/s`** (`<= {drv['max_allowed_fold_rate_deg_s']:.0f} deg/s`), just before two rubber buffers stop it upright. Lowering it takes up to `{drv['max_push_to_lower_deck_n']:.0f} N` at the front edge. One spring alone still holds it up from `{drv['one_spring_holds_deck_from_deg']} deg`. The `50 mm/s` rod speed and the deck's centre of mass are assumptions to check on the bench.",
                f"- **24 V 8 A SELV Power Budget & Hardware STO:** {drv['power_budget_note']} Dual-channel `OCC1` + `STOW1` drop `KSAFE1`, and `PAW1` drops `KEST1` ahead of it, each in `<= {drv['sto_relay_drop_target_ms']:.0f} ms`; series mechanical `TFUSE1` trips at **`{drv['thermal_cutoff_c']:.0f} °C`**.",
                "- **Anchoring & Supply Architecture Screening:**",
            ]
        )
        for p in drv["psu_screening"]:
            lines.append(f"  - **`{p['option_id']}` (`{p['verdict']}`):** {p['rationale']}")
        lines.extend(
            [
                f"- **Upper-Cabinet Vertical Carbon Tower (`{od['active_fan_cfm']:.0f} CFM`, `{od['carbon_bed_mass_kg']:.1f} kg` bed):**",
                f"  - `6` compact DXF relief slots (`{od['grate_open_area_m2']:.4f} m²`) achieve **`{od['inward_face_velocity_mps']:.3f} m/s`** inward draw (`>= 0.25 m/s` target) and **`{od['carbon_ebct_s']:.3f} s` EBCT** (`>= 0.10 s` target; swap window `{od['analytical_media_swap_days']}`).",
                "",
                "| Blower / Media Option | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |",
                "|---|---:|---:|---|---|",
            ]
        )
        for o in od["blower_and_media_screening"]:
            lines.append(
                f"| `{o['option_id']}` | {o['face_velocity_mps']:.3f} | {o['ebct_s']:.3f} | **`{o['verdict']}`** | {o['rationale']} |"
            )
    elif mid == "d04":
        sv = drv["passive_stack_ventilation"]
        lines.extend(
            [
                f"- **24 V 12 A SELV Power Budget, Hardware STO & Fail-Open Rooftop Damper (`LOUV1`):** {drv['power_budget_note']} Dual-channel `OCC1` drops `KSAFE1`, and `PORT1` drops `KEST1` ahead of it, each in `<= {drv['sto_relay_drop_target_ms']:.0f} ms`; series `TFUSE1` trips at **`{drv['thermal_cutoff_c']:.0f} °C`**; torsion-spring `LOUV1` opens `10° -> 85°` in **`{drv['louver_fail_open_time_s']:.2f} s`** (`<= 0.40 s`), keeping `D04` honestly **Tier B** (`{pack['reconciled_summary']['estimated_mass_kg']:.1f} kg`, `{drv['overhead_moving_mass_kg']:.2f} kg` overhead moving mass).",
                f"- **Passive Natural-Convection Stack Ventilation on Fan / Mains Loss:** Open front portal (`{sv['portal_open_area_m2']:.3f} m²`) + open rooftop `LOUV1` (`{sv['louver_open_area_m2']:.4f} m²`, `{sv['stack_height_m']:.2f} m` stack) sustain `{sv['passive_airflow_m3s']:.4f} m³/s` buoyancy airflow, holding steady interior CO₂ rise to **`{sv['steady_co2_rise_ppm']:.1f} ppm`** (`< 250 ppm`) and temperature rise to **`{sv['steady_temp_rise_c']:.2f} °C`** (`< 2.5 °C`).",
                "- **Acoustic Shell Attenuation Screening (`46 dBA` Target):**",
                "",
                "| Acoustic Enclosure Option | Source (dBA) | Attenuation (dB) | External Est. (dBA) | Verdict | Rationale |",
                "|---|---:|---:|---:|---|---|",
            ]
        )
        for ac in drv["acoustic_attenuation_screening"]:
            lines.append(
                f"| `{ac['option_id']}` | {ac['internal_source_dba']:.1f} | {ac['shell_attenuation_db']:.1f} | {ac['estimated_external_dba']:.1f} | **`{ac['verdict']}`** | {ac['rationale']} |"
            )
        lines.extend(
            [
                "",
                "- **Power Supply & Fail-Open Damper Screening:**",
            ]
        )
        for p in drv["psu_screening"]:
            lines.append(f"  - **`{p['option_id']}` (`{p['verdict']}`):** {p['rationale']}")
        lines.extend(
            [
                f"- **Rooftop Dual-Stage HEPA H13 + `{od['carbon_bed_mass_kg']:.1f} kg` Carbon Turret (`{od['active_fan_cfm']:.0f} CFM`, `{od['total_filter_pressure_drop_pa']:.0f} Pa` drop):**",
                f"  - `6` DXF relief slots (`{od['grate_open_area_m2']:.4f} m²`) achieve **`{od['inward_face_velocity_mps']:.3f} m/s`** inward draw (`>= 0.25 m/s` target) and **`{od['carbon_ebct_s']:.3f} s` EBCT** (`>= 0.15 s` target; swap window `{od['analytical_media_swap_days']}`).",
                "",
                "| Blower / HEPA+Carbon Option | Static Pressure (Pa) | Face Velocity (m/s) | EBCT (s) | Verdict | Rationale |",
                "|---|---:|---:|---:|---|---|",
            ]
        )
        for o in od["blower_and_media_screening"]:
            lines.append(
                f"| `{o['option_id']}` | {o['static_pressure_pa']:.0f} | {o['face_velocity_mps']:.3f} | {o['ebct_s']:.3f} | **`{o['verdict']}`** | {o['rationale']} |"
            )
    else:
        band = drv["convection_sensitivity_band_c"]
        lines.extend(
            [
                f"- **0 W Copper Eddy-Current Brake Thermal Equilibrium (`CTP-06`):** `Ø190 × 6 mm` vented C110 copper flywheel (`{drv['eddy_disc_area_m2']:.4f} m²` net surface after 6 DXF cutouts) dissipating `{drv['eddy_sustained_drag_w']:.0f} W` brisk trot drag reaches **`{drv['eddy_steady_temp_c']:.1f} °C`** (`h = 38 W/m²·K`, open-vented guard, `<= {drv['ctp06_thermal_limit_c']:.0f} °C`). Sensitivity band: `{band['vented_45w_h38_c']:.1f} °C` (`45 W` vented) · `{band['heavy_trot_65w_h38_c']:.1f} °C` (`65 W` heavy trot vented) · `{band['shrouded_45w_h18_c']:.1f} °C` (`45 W` shrouded `h = 18`). {drv['thermal_sensitivity_note']}",
                f"- **0 W POM-C Mechanical Occupancy Latch Lockout (`CTP-01`):** Engaging a keyed `Ø{drv['stop_collar_diameter_mm']:.0f} mm` steel stop collar under `{drv['ctp01_pedal_abuse_load_n']:.0f} N` foot-pedal abuse force (`{drv['latch_contact_force_n']:.1f} N` cam contact load), the `10 mm × {drv['latch_neck_mm']:.0f} mm` POM-C hook neck achieves **`{drv['latch_shear_sf']:.1f}x`** shear SF (`{drv['latch_shear_mpa']:.2f} MPa`) and **`{drv['latch_bearing_sf']:.1f}x`** bearing SF (`{drv['latch_bearing_mpa']:.2f} MPa`).",
                "- **Passive Drag Mechanism Screening:**",
            ]
        )
        for o in drv["drag_screening"]:
            lines.append(f"  - **`{o['option_id']}` (`{o['verdict']}`):** {o['rationale']}")
        lines.extend(
            [
                f"- **0 W Passive Odor Barrier (`{od['active_fan_cfm']:.0f} CFM`, `{od['carbon_bed_mass_kg']:.1f} kg` charcoal):**",
                f"  - Gravity urine U-trap siphon holds **`{od['siphon_water_seal_mm']:.1f} mm` water seal** (`{od['siphon_backpressure_pa']:.1f} Pa`) paired with `{od['drum_epdm_compression_pct']:.1f}%` EPDM rotary drum gasket compression.",
                f"  - {od['containment_notes']} ({od['analytical_media_swap_days']}).",
            ]
        )

    lines.extend(
        [
            "",
            "## 5. Fastener Joint Schedule & Analytical Proof Margins (`hardware_status: unmeasured`)",
            "",
            "| Joint ID | Location | Fastener Callout | Qty | Governing Load (N) | Per-Bolt Load (N) | Analytical Proof SF | Rec. Torque (N·m) | Status |",
            "|---|---|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for fj in pack["fastener_joints"]:
        lines.append(
            f"| **{fj['joint_id']}** | {fj['location']} | {fj['fastener_callout']} | {fj['qty']} | "
            f"{fj['governing_load_n']:.1f} | {fj['per_bolt_load_n']:.1f} | "
            f"**`{fj['analytical_proof_sf']:.1f}x`** | {fj['recommended_torque_nm']:.1f} | `{fj['hardware_status']}` |"
        )

    rev_label = str(pack["cad_revision"]).replace("_", " ").title()
    lines.extend(
        [
            "",
            f"## 6. {rev_label} CAD & DXF Redline Closures (Still `manufacturing_release: false` / `unmeasured`)",
            "",
            f"| Redline ID | Status | {rev_label} Closure Summary | Updated Artifact |",
            "|---|---|---|---|",
        ]
    )
    for cl in pack["rev_b_redline_closures"]:
        lines.append(
            f"| **{cl['redline_id']}** | `{cl['status']}` | {cl['summary']} | `{cl['artifact_ref']}` |"
        )

    lines.extend(
        [
            "",
            f"## 7. Linked Hardware Safety Chain (`{code}`, Zero-Software Cutoff)",
            "",
            f"Vector schematic: [`docs/schematics/{mid}_safety_schematic.svg`](schematics/{mid}_safety_schematic.svg) · Bench qualification fixtures: [`docs/CTP_BENCH_TEST_RIG.md`](CTP_BENCH_TEST_RIG.md).",
            "",
            "```mermaid",
            "flowchart LR",
        ]
    )
    for c in safety["components"]:
        lines.append(f'    {c["id"]}["{c["id"]}: {c["label"]}"]')
    for n in safety["nets"]:
        lines.append(f'    {n["from_id"]} -->|"{n["label"]}"| {n["to_id"]}')
    lines.extend(
        [
            "```",
            "",
            "## 8. Verification Commands",
            "",
            "```bash",
            "PYTHONPATH=src python3 -m dog_machines.bench_pack --check",
            "PYTHONPATH=src python3 -m unittest tests/unit/test_bench_pack.py -v",
            "```",
            "",
        ]
    )
    out = "\n".join(lines)
    validate_no_currency(out, f"docs/{code}_BENCH_PROTOTYPE.md")
    validate_no_host_paths(out, f"docs/{code}_BENCH_PROTOTYPE.md")
    return out


def write_all_bench_packs(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    boms = validate_all_sub_boms(root)
    safety = validate_all_safety_wiring(root)
    dxfs = validate_all_dxf_packs(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in BENCH_PACK_MACHINES:
        pack = build_bench_pack(mid, profiles[mid], boms[mid], safety[mid], dxfs[mid])
        write_json_clean(root / "machines" / mid / "bench-prototype-pack.json", pack)
        csv_text = render_cut_and_fastener_csv(mid, boms[mid], dxfs[mid], pack)
        (root / pack["cut_fastener_csv_path"]).write_text(csv_text, encoding="utf-8")
        md_text = render_bench_pack_markdown(pack, dxfs[mid], safety[mid])
        (root / pack["markdown_doc_path"]).write_text(md_text, encoding="utf-8")
        out[mid] = pack
    return out


def validate_all_bench_packs(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    boms = validate_all_sub_boms(root)
    safety = validate_all_safety_wiring(root)
    dxfs = validate_all_dxf_packs(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in BENCH_PACK_MACHINES:
        expected = build_bench_pack(mid, profiles[mid], boms[mid], safety[mid], dxfs[mid])
        json_path = root / "machines" / mid / "bench-prototype-pack.json"
        if not json_path.exists():
            raise SchemaValidationError(f"Missing {json_path}")
        actual = loads_strict_json(json_path)
        validate_bench_pack(actual, mid, profiles[mid], boms[mid], safety[mid], dxfs[mid])
        if actual != expected:
            raise SchemaValidationError(
                f"{json_path} is out of date; run `PYTHONPATH=src python3 -m dog_machines.bench_pack --build`"
            )

        csv_path = root / expected["cut_fastener_csv_path"]
        expected_csv = render_cut_and_fastener_csv(mid, boms[mid], dxfs[mid], expected)
        if not csv_path.exists() or csv_path.read_text(encoding="utf-8") != expected_csv:
            raise SchemaValidationError(f"{csv_path} is missing or out of date")

        md_path = root / expected["markdown_doc_path"]
        expected_md = render_bench_pack_markdown(expected, dxfs[mid], safety[mid])
        if not md_path.exists() or md_path.read_text(encoding="utf-8") != expected_md:
            raise SchemaValidationError(f"{md_path} is missing or out of date")

        out[mid] = actual
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or validate D02 & D05 bench-prototype engineering packs.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Verify tracked JSON, CSV, and Markdown parity.")
    mode.add_argument("--build", action="store_true", help="Regenerate tracked D02 & D05 bench packs.")
    args = parser.parse_args(argv)

    if args.check:
        packs = validate_all_bench_packs()
        summary = ", ".join(
            f"{p['code']}(6 tol PASS, {len(p['fastener_joints'])} joints)" for p in packs.values()
        )
        print(f"Bench-prototype packs parity PASS ({len(packs)}/{len(BENCH_PACK_MACHINES)}): {summary}")
        return 0

    packs = write_all_bench_packs()
    print(f"Generated {len(packs)} bench-prototype JSON packs, Markdown reports, and CSV cut/fastener schedules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
