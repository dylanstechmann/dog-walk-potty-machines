"""Zero-dependency two-track Residential Home-Fit & Odor/Safety scorecard generator."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from dog_machines.d06_hil import CONTINUOUS_KEYS, d06_console_meta, playback_markers
from dog_machines.dog_envelopes import DogEnvelope, check_dog_fit, load_dog_envelopes
from dog_machines.ledger import (
    EXPECTED_MACHINE_IDS,
    loads_strict_json,
    repo_root_from_module,
    validate_all_profiles,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.safety_hil import validate_hil_report
from dog_machines.test_rig import validate_ctp_test_rig
from dog_machines.scad_pipeline import REQUIRED_PART_NAMES, get_machine_explode_offsets_m
from dog_machines.schemas import (
    GODOT_CATALOG_SCHEMA,
    HOME_FIT_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    validate_status_boundary,
)

# Published, editable residential gate constants (zero hidden weighted scores)
DOORWAY_MIN_DIM_LIMIT_MM = 760.0       # Standard 30 in interior residential doorway
DOORWAY_MID_DIM_LIMIT_MM = 1980.0      # Standard 78 in residential doorway height
HOME_DEPLOYED_AREA_CAP_M2 = 1.60       # Dog slat-mill + relief zone residential floor budget
HOME_ROLLABLE_MASS_CAP_KG = 80.0       # Rollable indoor furniture ceiling
OVERHEAD_MOVING_MASS_CAP_KG = 0.75     # Tier A overhead moving mass ceiling
HOME_ACOUSTIC_CAP_DBA = 58.0           # Canine-tolerant indoor sound budget


def _evaluate_machine_row(
    profile: dict[str, Any],
    envelopes: dict[str, DogEnvelope],
) -> dict[str, Any]:
    mid = profile["machine_id"]
    dims = profile["dimensions"]
    stowed = sorted(float(x) for x in dims["stowed_footprint_mm"])
    deployed = [float(x) for x in dims["deployed_footprint_mm"]]
    deployed_area_m2 = round((deployed[0] * deployed[1]) / 1_000_000.0, 3)

    doorway_min_mm = stowed[0]
    doorway_mid_mm = stowed[1]
    doorway_pass = (
        doorway_min_mm <= DOORWAY_MIN_DIM_LIMIT_MM
        and doorway_mid_mm <= DOORWAY_MID_DIM_LIMIT_MM
    )

    mass_kg = float(dims["estimated_mass_kg"])
    overhead_kg = float(dims["overhead_moving_mass_kg"])
    mech = profile["mechanics"]
    odor = profile["odor_and_hygiene"]
    noise_dba = float(mech["estimated_noise_dba"])
    power_class = str(mech["power_class"])
    electronics_required = bool(mech["electronics_required"])
    commercial_plumbing = bool(mech.get("commercial_plumbing_required", False))
    odor_tier = str(odor["odor_control_tier"])

    if commercial_plumbing or power_class == "commercial_plumbed_240v":
        track = "commercial_benchmark"
    elif not electronics_required:
        track = "track_2_zero_electronics"
    else:
        track = "track_1_automated_home"

    flags: list[str] = []
    if doorway_min_mm > DOORWAY_MIN_DIM_LIMIT_MM:
        flags.append("doorway_width_gt_760mm")
    if doorway_mid_mm > DOORWAY_MID_DIM_LIMIT_MM:
        flags.append("doorway_height_gt_1980mm")
    if deployed_area_m2 > HOME_DEPLOYED_AREA_CAP_M2:
        flags.append("deployed_area_gt_1.60m2")
    if mass_kg > HOME_ROLLABLE_MASS_CAP_KG:
        flags.append("mass_gt_80kg")
    if overhead_kg > OVERHEAD_MOVING_MASS_CAP_KG:
        flags.append("overhead_moving_mass_gt_0.75kg")
    if noise_dba > HOME_ACOUSTIC_CAP_DBA:
        flags.append("acoustic_gt_58dba")
    if commercial_plumbing or power_class == "commercial_plumbed_240v":
        flags.append("commercial_plumbing_required")
    if track == "track_1_automated_home" and odor_tier != "high":
        flags.append("odor_control_below_high")
    if track == "track_2_zero_electronics" and odor_tier == "low":
        flags.append("odor_control_low")

    if (
        not doorway_pass
        or deployed_area_m2 > HOME_DEPLOYED_AREA_CAP_M2
        or commercial_plumbing
        or power_class == "commercial_plumbed_240v"
    ):
        tier = "Tier C"
    elif len(flags) == 0:
        tier = "Tier A"
    else:
        tier = "Tier B"

    dog_fit: dict[str, Any] = {}
    supported_sizes: list[str] = []
    for size_id in ("small_8kg", "medium_22kg", "large_38kg"):
        fit = check_dog_fit(profile, envelopes[size_id])
        dog_fit[size_id] = fit.to_dict()
        if fit.fits:
            supported_sizes.append(envelopes[size_id].short_key)

    return {
        "machine_id": mid,
        "code": profile["code"],
        "display_name": profile["display_name"],
        "short_name": profile["short_name"],
        "track": track,
        "home_fit_tier": tier,
        "doorway_pass": doorway_pass,
        "doorway_min_mm": round(doorway_min_mm, 1),
        "doorway_mid_mm": round(doorway_mid_mm, 1),
        "stowed_footprint_mm": [round(x, 1) for x in dims["stowed_footprint_mm"]],
        "deployed_footprint_mm": [round(x, 1) for x in deployed],
        "deployed_area_m2": deployed_area_m2,
        "estimated_mass_kg": round(mass_kg, 2),
        "overhead_moving_mass_kg": round(overhead_kg, 2),
        "estimated_noise_dba": round(noise_dba, 1),
        "power_class": power_class,
        "electronics_required": electronics_required,
        "odor_control_tier": odor_tier,
        "negative_pressure_fan_cfm": float(odor["negative_pressure_fan_cfm"]),
        "carbon_bed_mass_kg": float(odor["carbon_bed_mass_kg"]),
        "supported_dog_sizes": supported_sizes,
        "dog_fit": dog_fit,
        "tier_flags": flags,
        "anchoring_note": profile["safety_architecture"]["anchoring_method"],
    }


def evaluate_home_fit(
    profiles: dict[str, dict[str, Any]],
    envelopes: dict[str, DogEnvelope],
) -> dict[str, Any]:
    rows = [_evaluate_machine_row(profiles[mid], envelopes) for mid in EXPECTED_MACHINE_IDS]
    tier_counts = {
        "Tier A": [r["code"] for r in rows if r["home_fit_tier"] == "Tier A"],
        "Tier B": [r["code"] for r in rows if r["home_fit_tier"] == "Tier B"],
        "Tier C": [r["code"] for r in rows if r["home_fit_tier"] == "Tier C"],
    }
    return {
        "schema": HOME_FIT_SCHEMA,
        "schema_version": 1,
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "gate_thresholds": {
            "doorway_min_dim_limit_mm": DOORWAY_MIN_DIM_LIMIT_MM,
            "doorway_mid_dim_limit_mm": DOORWAY_MID_DIM_LIMIT_MM,
            "home_deployed_area_cap_m2": HOME_DEPLOYED_AREA_CAP_M2,
            "home_rollable_mass_cap_kg": HOME_ROLLABLE_MASS_CAP_KG,
            "overhead_moving_mass_cap_kg": OVERHEAD_MOVING_MASS_CAP_KG,
            "home_acoustic_cap_dba": HOME_ACOUSTIC_CAP_DBA,
        },
        "tier_summary": tier_counts,
        "machines": rows,
    }


def render_home_fit_markdown(summary: dict[str, Any]) -> str:
    rows = summary["machines"]
    t1 = [r for r in rows if r["track"] == "track_1_automated_home"]
    t2 = [r for r in rows if r["track"] == "track_2_zero_electronics"]
    tc = [r for r in rows if r["track"] == "commercial_benchmark"]

    def _table(items: list[dict[str, Any]]) -> list[str]:
        lines = [
            "| ID | Concept | Tier | Doorway (`d_min`) | Deployed Area | Mass | Overhead Moving | Noise | Odor Control | Dog Sizes | Notes / Flags |",
            "|---|---|---|---|---:|---:|---:|---:|---|---|---|",
        ]
        for r in items:
            dw = f"{'PASS' if r['doorway_pass'] else 'FAIL'} ({r['doorway_min_mm']:.0f} mm)"
            dogs = ", ".join(r["supported_dog_sizes"])
            notes = r["anchoring_note"]
            if r["tier_flags"]:
                notes += "; flags: " + ", ".join(r["tier_flags"])
            lines.append(
                f"| **{r['code']}** | {r['short_name']} | **{r['home_fit_tier']}** | {dw} | "
                f"{r['deployed_area_m2']:.2f} m^2 | {r['estimated_mass_kg']:.1f} kg | "
                f"{r['overhead_moving_mass_kg']:.2f} kg | {r['estimated_noise_dba']:.0f} dBA | "
                f"{r['odor_control_tier']} ({r['negative_pressure_fan_cfm']:.0f} CFM) | "
                f"{dogs} | {notes} |"
            )
        return lines

    lines = [
        "# Residential Home-Fit, Odor & Canine Safety Scorecard (`D01`–`D06`)",
        "",
        "> **Honest Status Boundary:** Personal hobby and learning project developed with assistance from AI tools. All OpenSCAD models, doorway/footprint/mass gates, odor-containment assumptions, and Godot simulations are **concept studies pending owner review**.",
        ">",
        "> - `simulation_only: true` | `physical_operation_authorized: false` | `manufacturing_release: false` | `human_review_required: true` | `veterinary_or_animal_tested: false`",
        "> - All safety interlock thresholds, acoustic estimates, and odor filtration rates are design assumptions and remain **`unmeasured`** on real hardware.",
        "",
        "## 1. Executive Summary",
        "",
        f"- **Tier A (Home-Ready Concept — Simulation Only):** {', '.join(summary['tier_summary']['Tier A'])}",
        f"- **Tier B (Conditional Home Fit — Explicit Trade-offs):** {', '.join(summary['tier_summary']['Tier B'])}",
        f"- **Tier C (Commercial / Non-Home Benchmark):** {', '.join(summary['tier_summary']['Tier C'])}",
        "",
        "## 2. Published Gate Rules (Zero Hidden Weights)",
        "",
        f"- **Doorway Pass:** Stowed minimum dimension `<= {DOORWAY_MIN_DIM_LIMIT_MM:.0f} mm` (30 in residential interior door) and middle dimension `<= {DOORWAY_MID_DIM_LIMIT_MM:.0f} mm`.",
        f"- **Deployed Floor Budget:** `<= {HOME_DEPLOYED_AREA_CAP_M2:.2f} m^2` for residential Tier A/B.",
        f"- **Rollable Mass Cap:** `<= {HOME_ROLLABLE_MASS_CAP_KG:.0f} kg` for Tier A residential machines.",
        f"- **Overhead Moving Mass Cap:** `<= {OVERHEAD_MOVING_MASS_CAP_KG:.2f} kg` for Tier A (`0.00 kg` preferred for canine head/back clearance).",
        f"- **Canine Acoustic Budget:** `<= {HOME_ACOUSTIC_CAP_DBA:.0f} dBA` estimated operating level.",
        "- **Odor Control Gate:** `high` (airtight waste seal + active negative-pressure carbon filtration) for Track 1 Tier A; `medium` or `high` (airtight mechanical trapdoor + charcoal vent) for Track 2 zero-electronics Tier A.",
        "",
        "## 3. Track 1 — Automated Powered Home Concepts",
        "",
        *_table(t1),
        "",
        "## 4. Track 2 — Zero-Electronics Mechanical Home Concepts (`0 W`)",
        "",
        *_table(t2),
        "",
        "## 5. Commercial Non-Home Benchmark (`Tier C`)",
        "",
        *_table(tc),
        "",
        "## 6. Verification Command",
        "",
        "```bash",
        "PYTHONPATH=src python3 -m dog_machines.home_fit --check",
        "```",
        "",
    ]
    return "\n".join(lines)


PART_DISPLAY_TITLES: dict[str, str] = {
    "frame": "Structural Chassis & Frame",
    "belt": "Walking Deck / Slat-Belt Drive",
    "potty_gate": "Waste Capture Gate / Scraper",
    "waste_drawer": "Sealed Waste & Liquid Drawer",
    "wash_bar": "Rinse Manifold & Air-Knife Bar",
    "odor_fan": "Negative-Pressure Carbon Blower",
    "safety_guard": "Splash & Pinch Guard Panels",
    "dog_proxy": "Canine Size Envelope Proxy",
}

DXF_PLATE_TO_PART: dict[str, str] = {
    "d01_chassis_side_rail_plate": "frame",
    "d01_rear_sump_funnel_blank": "frame",
    "d01_rear_potty_relief_grate": "frame",
    "d01_carbon_plenum_baffle": "odor_fan",
    "d01_tpe_birch_slat_core": "belt",
    "d01_rear_splash_guard_panel": "safety_guard",
    "d02_side_chassis_plate": "frame",
    "d02_sump_drip_pan": "frame",
    "d02_carbon_baffle_plate": "frame",
    "d02_perforated_slat_profile": "belt",
    "d02_scraper_blade_bar": "potty_gate",
    "d02_splash_guard_panel": "safety_guard",
    "d03_wall_cabinet_side_panel": "frame",
    "d03_french_cleat_wall_bar": "frame",
    "d03_fold_deck_side_rail": "belt",
    "d03_relief_grate_compact": "potty_gate",
    "d03_carbon_tower_baffle": "odor_fan",
    "d03_telescoping_splash_wing": "safety_guard",
    "d04_base_plinth_side_plate": "frame",
    "d04_acoustic_arch_side_frame": "frame",
    "d04_booth_relief_grate": "frame",
    "d04_rooftop_turret_baffle": "odor_fan",
    "d04_tpe_birch_slat_core": "belt",
    "d04_interior_splash_liner": "safety_guard",
    "d05_birch_side_cheek": "frame",
    "d05_eddy_flywheel_disc": "frame",
    "d05_grate_support_frame": "frame",
    "d05_pedal_crank_arm": "potty_gate",
    "d05_weight_interlock_latch": "potty_gate",
    "d05_splash_guard_panel": "safety_guard",
}

BUILD_GUIDE_STAGE_PARTS: dict[str, dict[str, tuple[list[str], list[str]]]] = {
    "d01": {
        "STG-D01-01": (["frame"], []),
        "STG-D01-02": (["belt"], ["frame"]),
        "STG-D01-03": (["potty_gate", "wash_bar", "waste_drawer"], ["frame", "belt"]),
        "STG-D01-04": (["odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer"]),
        "STG-D01-05": (["safety_guard"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan"]),
        "STG-D01-06": (["frame", "potty_gate", "wash_bar", "odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan", "safety_guard"]),
        "STG-D01-07": (["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"], ["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"]),
    },
    "d02": {
        "STG-D02-01": (["frame"], []),
        "STG-D02-02": (["belt"], ["frame"]),
        "STG-D02-03": (["potty_gate", "wash_bar", "waste_drawer"], ["frame", "belt"]),
        "STG-D02-04": (["odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer"]),
        "STG-D02-05": (["safety_guard"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan"]),
        "STG-D02-06": (["frame"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan", "safety_guard"]),
        "STG-D02-07": (["belt", "potty_gate", "wash_bar", "odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan", "safety_guard"]),
        "STG-D02-08": (["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"], ["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"]),
    },
    "d03": {
        "STG-D03-01": (["frame"], []),
        "STG-D03-02": (["belt"], ["frame"]),
        "STG-D03-03": (["potty_gate", "wash_bar", "waste_drawer"], ["frame", "belt"]),
        "STG-D03-04": (["odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer"]),
        "STG-D03-05": (["safety_guard"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan"]),
        "STG-D03-06": (["frame", "potty_gate", "wash_bar", "odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "odor_fan", "safety_guard"]),
        "STG-D03-07": (["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"], ["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"]),
    },
    "d04": {
        "STG-D04-01": (["frame"], []),
        "STG-D04-02": (["belt"], ["frame"]),
        "STG-D04-03": (["potty_gate", "wash_bar", "waste_drawer"], ["frame", "belt"]),
        "STG-D04-04": (["safety_guard"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer"]),
        "STG-D04-05": (["odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "safety_guard"]),
        "STG-D04-06": (["frame", "potty_gate", "wash_bar", "odor_fan"], ["frame", "belt", "potty_gate", "wash_bar", "waste_drawer", "safety_guard", "odor_fan"]),
        "STG-D04-07": (["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"], ["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan", "safety_guard"]),
    },
    "d05": {
        "STG-D05-01": (["frame"], []),
        "STG-D05-02": (["frame"], ["frame"]),
        "STG-D05-03": (["belt"], ["frame"]),
        "STG-D05-04": (["frame", "belt"], ["frame", "belt"]),
        "STG-D05-05": (["potty_gate"], ["frame", "belt"]),
        "STG-D05-06": (["waste_drawer", "wash_bar", "odor_fan"], ["frame", "belt", "potty_gate"]),
        "STG-D05-07": (["safety_guard"], ["frame", "belt", "potty_gate", "waste_drawer", "wash_bar", "odor_fan"]),
    },
}

# Analytical electrical power draw profiles (W, hardware_status="unmeasured")
# D02 & D05 match Wave 3 bench_pack.py budgets (D02: 288 W PSU, 225 W wash peak; D05: 0 W)
MACHINE_POWER_PROFILES_W: dict[str, dict[str, Any]] = {
    "d01": {
        "psu_rated_w": 240.0,
        "standby_w": 6.0,
        "fan_w": 22.0,
        "walk_max_w": 0.0,
        "waste_capture_w": 38.0,
        "wash_and_dry_w": 155.0,
        "hardware_status": "unmeasured",
    },
    # D02 wash peak: 6 standby + 28 fan + 191 wash_and_dry = 225.0 W (matches bench-prototype-pack.json
    # itemized 45 index + 28 blower + 140 heater + 12 solenoid; fan-off total = 197.0 W).
    "d02": {
        "psu_rated_w": 288.0,
        "standby_w": 6.0,
        "fan_w": 28.0,
        "walk_max_w": 139.2,
        "waste_capture_w": 52.0,
        "wash_and_dry_w": 191.0,
        "hardware_status": "unmeasured",
    },
    "d03": {
        "psu_rated_w": 192.0,
        "standby_w": 5.0,
        "fan_w": 19.0,
        "walk_max_w": 0.0,
        "waste_capture_w": 32.0,
        "wash_and_dry_w": 115.0,
        "hardware_status": "unmeasured",
    },
    "d04": {
        "psu_rated_w": 288.0,
        "standby_w": 6.0,
        "fan_w": 42.0,
        "walk_max_w": 0.0,
        "waste_capture_w": 38.0,
        "wash_and_dry_w": 171.0,
        "hardware_status": "unmeasured",
    },
    "d05": {
        "psu_rated_w": 0.0,
        "standby_w": 0.0,
        "fan_w": 0.0,
        "walk_max_w": 0.0,
        "waste_capture_w": 0.0,
        "wash_and_dry_w": 0.0,
        "hardware_status": "unmeasured",
    },
    "d06": {
        "psu_rated_w": 1200.0,
        "standby_w": 18.0,
        "fan_w": 95.0,
        "walk_max_w": 360.0,
        "waste_capture_w": 420.0,
        "wash_and_dry_w": 780.0,
        "hardware_status": "unmeasured",
    },
}


def _part_safety_metadata(
    part_name: str,
    profile: dict[str, Any],
    safety: dict[str, Any],
) -> tuple[str, str, list[str]]:
    """Map an OpenSCAD subassembly to its Hardware-STO safety domain and CTP IDs
    using the machine's actual walking_mode and safety-wiring.json component IDs."""
    electronics_req = bool(profile["mechanics"]["electronics_required"])
    walking_mode = str(profile["mechanics"]["walking_mode"])
    arch = str(safety.get("architecture_class", ""))
    comp_ids = {str(c["id"]) for c in safety.get("components", [])}

    if not electronics_req:
        mapping = {
            "frame": ("DOM-KINETIC", "0 W Baltic birch frame + EDDY1 copper eddy flywheel; static stability verified via CTP-06 (unmeasured)", ["CTP-06"]),
            "belt": ("DOM-KINETIC", "Dog-paced curved slat deck (PAW_DRV, <= 3.5 mm gap); zero motors, self-stops when dog pauses (unmeasured)", ["CTP-02", "CTP-06"]),
            "potty_gate": ("DOM-MECH-INT", "0 W POM-C latch cam (CAM_LCK) + WT_SPR deck-weight springs block PEDAL1 whenever dog stands on deck; DRUM1 fails closed (unmeasured)", ["CTP-01", "CTP-03"]),
            "waste_drawer": ("DOM-WASTE-SEAL", "Gasketed drop bin + 35 mm water-seal gravity urine U-trap siphon (unmeasured)", ["CTP-04", "CTP-05"]),
            "wash_bar": ("DOM-WASTE-SEAL", "0 W manual pull squeegee & drip tray (zero electric pump or heater, unmeasured)", ["CTP-04"]),
            "odor_fan": ("DOM-WASTE-SEAL", "0 W passive 0.9 kg activated-carbon diffusion chimney (CHAR1, 0 CFM, unmeasured)", ["CTP-05"]),
            "safety_guard": ("DOM-KINETIC", "6 mm polycarbonate rear splash guard (590 mm tall, unmeasured)", ["CTP-02", "CTP-04"]),
            "dog_proxy": ("ENVELOPE", "Synthetic canine clearance proxy (small/medium/large); zero live-animal testing", ["CTP-01", "CTP-06"]),
        }
        return mapping[part_name]

    # Belt / walking deck safety path derived from actual walking_mode & safety-wiring components
    if walking_mode == "dog_paced_slat_mill":
        if "SPR_BRK" in comp_ids:
            belt_domain = "DOM-PASSIVE / KINETIC"
            belt_note = "Dog-paced non-motorized slat deck (<= 3.5 mm gap) with SPR_BRK passive brake/hold; zero belt drive motor (unmeasured)"
        elif "STRUT1" in comp_ids:
            belt_domain = "DOM-PASSIVE / KINETIC"
            belt_note = "Dog-paced non-motorized fold-away slat deck (<= 3.5 mm gap) with STRUT1 damped gas struts & floor latch (unmeasured)"
        else:
            belt_domain = "DOM-PASSIVE / KINETIC"
            belt_note = "Dog-paced non-motorized slat deck (<= 3.5 mm gap); zero drive motor, stops immediately when dog stops (unmeasured)"
    elif "BELT_M" in comp_ids:
        belt_domain = "DOM-ACT (STO-GATED)"
        belt_note = "BELT_M soft-start belt drive gated upstream by dual-channel force-guided KSAFE1 + zero-power spring brake SPR_BRK (unmeasured)"
    else:
        belt_domain = "DOM-ACT (STO-GATED)"
        belt_note = "CONV_M commercial slat conveyor gated upstream by dual-channel force-guided KSAFE1 & PULL1 E-stop cords (unmeasured)"

    # Safety guard / physical trip sensor derived from safety-wiring components
    if "STOW1" in comp_ids:
        guard_note = "Splash guard + fold-away frame paired with STOW1 deck fold-stow NC hardware interlock switch (unmeasured)"
    elif "PORT1" in comp_ids:
        guard_note = "Booth enclosure splash shield paired with PORT1 open-portal guard & E-stop hardware trip switch (unmeasured)"
    elif "PULL1" in comp_ids:
        guard_note = "Commercial tunnel splash side walls paired with PULL1 dual-end E-stop pull cords (unmeasured)"
    else:
        guard_note = "Physical splash & anti-pinch barrier paired with PAW1 roller-apron NC hardware trip switch & E-stop (unmeasured)"

    # Wash / rinse bar derived from actual valve / UV-C shutter components
    if "UV_SH" in comp_ids:
        wash_note = "UVC_H hot-rinse & UV-C chamber gated by KSAFE1, series 40 C TFUSE1 thermal cutoff, and fail-closed UV_SH shutter (unmeasured)"
    elif "MIST_V" in comp_ids:
        wash_note = "MIST_V compact mist-rinse valve gated by KSAFE1 AND series 40 C mechanical bimetallic thermal cutoff TFUSE1 (unmeasured)"
    else:
        wash_note = "WASH_V rinse manifold/heater gated by KSAFE1 AND series 40 C mechanical bimetallic thermal cutoff TFUSE1 (unmeasured)"

    # Waste gate / capture actuator derived from safety-wiring components
    if "SCRP_M" in comp_ids:
        gate_note = "SCRP_M under-deck scraper actuator strictly de-energized by OCC1 -> KSAFE1 whenever deck is occupied (unmeasured)"
    elif "MAC_P" in comp_ids:
        gate_note = "MAC_P plumbed macerator & flush actuator strictly de-energized by OCC1 -> KSAFE1 whenever tunnel is occupied (unmeasured)"
    else:
        gate_note = "GATE_M rotary waste seal gearmotor strictly de-energized by OCC1 -> KSAFE1 whenever deck is occupied (unmeasured)"

    # Frame passive safeguard note
    if "LOUV1" in comp_ids:
        frame_note = f"Grounded/isolated booth frame ({arch}) with LOUV1 fail-open exhaust louver; 1.5x static proof (unmeasured)"
    elif "STRUT1" in comp_ids:
        frame_note = f"Stud-anchored wall cabinet & fold frame ({arch}) with STRUT1 damped gas struts; 1.5x load proof (unmeasured)"
    else:
        frame_note = f"Grounded/isolated frame housing ({arch}); static 1.5x load & anti-tip anchor proof (unmeasured)"

    mapping_pwr = {
        "frame": ("DOM-SUPPLY / STRUCT", frame_note, ["CTP-04", "CTP-06"]),
        "belt": (belt_domain, belt_note, ["CTP-01", "CTP-02", "CTP-03"] if "DOM-ACT" in belt_domain else ["CTP-02", "CTP-06"]),
        "potty_gate": ("DOM-ACT (STO-GATED)", gate_note, ["CTP-01", "CTP-03"]),
        "waste_drawer": ("DOM-PASSIVE", "Slide-out sealed waste hopper & liquid cassette behind negative-pressure sump seal (unmeasured)", ["CTP-04", "CTP-05"]),
        "wash_bar": ("DOM-ACT (STO + 40 C)", wash_note, ["CTP-01", "CTP-04"]),
        "odor_fan": ("DOM-PASSIVE", "FAN1 dedicated continuous negative-pressure carbon blower rail drawing odor inward (unmeasured)", ["CTP-05"]),
        "safety_guard": ("DOM-STO", guard_note, ["CTP-02", "CTP-04"]),
        "dog_proxy": ("ENVELOPE", "Synthetic canine clearance proxy (small/medium/large); triggers OCC1 occupancy interlock when on deck", ["CTP-01", "CTP-06"]),
    }
    return mapping_pwr[part_name]


def _build_part_inspector(
    mid: str,
    profile: dict[str, Any],
    sub_bom: dict[str, Any],
    safety: dict[str, Any],
    dxf_pack: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    by_part: dict[str, list[dict[str, Any]]] = {p: [] for p in REQUIRED_PART_NAMES}
    for grp in sub_bom.get("groups", {}).values():
        for item in grp.get("parts", []):
            sp = str(item["scad_part"])
            if sp in by_part:
                by_part[sp].append(
                    {
                        "name": item["name"],
                        "material": item["material"],
                        "qty": int(item["qty"]),
                        "est_mass_kg": round(float(item["est_mass_kg"]), 3),
                        "moving": bool(item["moving"]),
                    }
                )

    dxf_by_part: dict[str, list[str]] = {p: [] for p in REQUIRED_PART_NAMES}
    if dxf_pack is not None:
        for plate in dxf_pack.get("plates", []):
            pid = str(plate["plate_id"])
            sp = DXF_PLATE_TO_PART.get(pid)
            if sp is not None:
                dxf_by_part[sp].append(f"{pid}.dxf ({plate['material']}, {float(plate['thickness_mm']):.0f} mm)")

    inspector: dict[str, dict[str, Any]] = {}
    for pname in REQUIRED_PART_NAMES:
        items = by_part[pname]
        total_m = round(sum(float(x["est_mass_kg"]) for x in items), 3)
        domain_tag, sto_note, ctps = _part_safety_metadata(pname, profile, safety)
        inspector[pname] = {
            "part_name": pname,
            "display_name": PART_DISPLAY_TITLES[pname],
            "sub_bom_mass_kg": total_m,
            "sub_bom_parts": items,
            "dxf_plates": dxf_by_part[pname],
            "safety_domain": domain_tag,
            "sto_chain_note": sto_note,
            "ctp_protocols": ctps,
            "hardware_status": "unmeasured",
        }
    return inspector


def _build_machine_build_guide(mid: str, root: Path) -> dict[str, Any]:
    manual_path = root / "machines" / mid / "build-manual.json"
    if not manual_path.exists():
        return {}
    manual = loads_strict_json(manual_path)
    stage_map = BUILD_GUIDE_STAGE_PARTS.get(mid, {})
    stages_out: list[dict[str, Any]] = []
    for stg in manual.get("assembly_stages", []):
        sid = str(stg["stage_id"])
        active_parts, completed_parts = stage_map.get(sid, (["frame"], []))
        stages_out.append(
            {
                "stage_num": int(stg["stage_num"]),
                "stage_id": sid,
                "title": str(stg["title"]),
                "active_parts": list(active_parts),
                "completed_parts": list(completed_parts),
                "dxf_plates": list(stg.get("dxf_plates", [])),
                "printable_parts": list(stg.get("printable_parts", [])),
                "fastener_joints": list(stg.get("fastener_joints", [])),
                "tolerance_checks": list(stg.get("tolerance_checks", [])),
                "instructions": list(stg.get("instructions", [])),
            }
        )
    return {
        "cad_revision": str(manual.get("cad_revision", "")),
        "power_architecture": str(manual.get("power_architecture", "")),
        "mains_safety_warning": str(manual.get("mains_safety_warning", "")),
        "electrical_wire_count": int(manual.get("electrical_wire_count", 0)),
        "mechanical_linkage_count": len(manual.get("mechanical_linkages", [])),
        "stage_count": len(stages_out),
        "pre_power_safety_gates": list(manual.get("pre_power_safety_gates", [])),
        "stages": stages_out,
        "hardware_status": "unmeasured",
    }


# Godot interactive HIL Console channel definitions & 3D highlighted subassemblies
HIL_CONSOLE_META: dict[str, dict[str, Any]] = {
    "HIL-01": {
        "short_title": "Occupied wash cycle",
        "highlight_parts": ["belt", "wash_bar", "potty_gate"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-02": {
        "short_title": "Apron trip",
        "highlight_parts": ["belt", "safety_guard"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "belt_mps", "label": "Belt Speed", "unit": "m/s", "min_val": 0.0, "max_val": 0.55, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
            {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V STO", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-03": {
        "short_title": "Mains loss in motion",
        "highlight_parts": ["frame", "belt"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "belt_mps", "label": "Wash Belt", "unit": "m/s", "min_val": 0.0, "max_val": 0.55, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
            {"key": "psu_v", "label": "24 V PSU", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "AC Loss 0 V", "color_hex": "#f59e0b"},
        ],
    },
    "HIL-04": {
        "short_title": "Heater short",
        "highlight_parts": ["wash_bar"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "temp_c", "label": "Heater Temp", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
            {"key": "wash_w", "label": "WASH_V Power", "unit": "W", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-05": {
        "short_title": "Blower stall",
        "highlight_parts": ["odor_fan", "wash_bar"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "odor_ppm", "label": "Sump Odor", "unit": "ppm", "min_val": 0.0, "max_val": 14.0, "limit_val": 10.0, "limit_label": "10 ppm Comfort", "color_hex": "#f59e0b"},
            {"key": "wash_w", "label": "Blocked Wash", "unit": "W", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-06": {
        "short_title": "Welded occupancy contact",
        "highlight_parts": ["frame", "belt", "wash_bar"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "dom_act_v", "label": "DOM-ACT Latch", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "Cross-Fault 0 V", "color_hex": "#f59e0b"},
        ],
    },
    "HIL-07": {
        "short_title": "Pedal lockout",
        "highlight_parts": ["potty_gate", "belt"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "drum_rot_deg", "label": "Drum Slip", "unit": "deg", "min_val": 0.0, "max_val": 1.4, "limit_val": 1.0, "limit_label": "1.0 deg Limit", "color_hex": "#22c55e"},
            {"key": "pedal_n", "label": "Pedal Abuse", "unit": "N", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#f59e0b"},
        ],
    },
    "HIL-08": {
        "short_title": "Drum return and brake heat",
        "highlight_parts": ["frame", "potty_gate"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "eddy_temp_c", "label": "Eddy Disc", "unit": "C", "min_val": 20.0, "max_val": 50.0, "limit_val": 45.0, "limit_label": "45.0 C Limit", "color_hex": "#f59e0b"},
            {"key": "drum_deg", "label": "Drum Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-09": {
        "short_title": "Occupied mist cycle",
        "highlight_parts": ["belt", "potty_gate", "wash_bar"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-10": {
        "short_title": "Deck unlatch",
        "highlight_parts": ["belt", "safety_guard"],
        "fault_onset_x": 0.02,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "fold_rate_deg_s", "label": "Fold Rate", "unit": "deg/s", "min_val": 0.0, "max_val": 50.0, "limit_val": 45.0, "limit_label": "45 deg/s Limit", "color_hex": "#22c55e"},
            {"key": "fold_angle_deg", "label": "Deck Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-11": {
        "short_title": "Mist heater short",
        "highlight_parts": ["wash_bar"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "temp_c", "label": "Mist Heater", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
            {"key": "mist_w", "label": "MIST_V Power", "unit": "W", "min_val": 0.0, "max_val": 140.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-12": {
        "short_title": "Occupied rinse cycle",
        "highlight_parts": ["belt", "potty_gate", "wash_bar"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-13": {
        "short_title": "Drum return on power loss",
        "highlight_parts": ["potty_gate", "belt"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "drum_deg", "label": "Drum Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#a78bfa"},
            {"key": "deck_mps", "label": "Deck Coast", "unit": "m/s", "min_val": 0.0, "max_val": 1.8, "limit_val": 0.0, "limit_label": "", "color_hex": "#22c55e"},
        ],
    },
    "HIL-14": {
        "short_title": "Rinse heater short",
        "highlight_parts": ["wash_bar"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "temp_c", "label": "Rinse Heater", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
            {"key": "wash_w", "label": "WASH_V Power", "unit": "W", "min_val": 0.0, "max_val": 180.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-15": {
        "short_title": "Occupied booth",
        "highlight_parts": ["belt", "potty_gate", "wash_bar"],
        "fault_onset_x": 20.0,
        "trace_x_key": "t_ms",
        "trace_x_unit": "ms",
        "trace_channels": [
            {"key": "dom_act_v", "label": "DOM-ACT Bus", "unit": "V", "min_val": 0.0, "max_val": 26.0, "limit_val": 0.5, "limit_label": "0.5 V Safe Cut", "color_hex": "#38bdf8"},
        ],
    },
    "HIL-16": {
        "short_title": "Fan loss and louver travel",
        "highlight_parts": ["odor_fan", "potty_gate"],
        "fault_onset_x": 0.02,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "louver_deg", "label": "LOUV1 Angle", "unit": "deg", "min_val": 0.0, "max_val": 95.0, "limit_val": 85.0, "limit_label": "85 deg Open", "color_hex": "#22c55e"},
            {"key": "co2_rise_ppm", "label": "Booth CO2", "unit": "ppm", "min_val": 0.0, "max_val": 340.0, "limit_val": 250.0, "limit_label": "250 ppm Cap", "color_hex": "#f59e0b"},
        ],
    },
    "HIL-17": {
        "short_title": "Booth heater short",
        "highlight_parts": ["wash_bar"],
        "fault_onset_x": 0.0,
        "trace_x_key": "t_s",
        "trace_x_unit": "s",
        "trace_channels": [
            {"key": "temp_c", "label": "Booth Heater", "unit": "C", "min_val": 20.0, "max_val": 45.0, "limit_val": 40.0, "limit_label": "40.0 C TFUSE1", "color_hex": "#ef4444"},
            {"key": "wash_w", "label": "WASH_V Power", "unit": "W", "min_val": 0.0, "max_val": 190.0, "limit_val": 0.0, "limit_label": "", "color_hex": "#38bdf8"},
        ],
    },
    **d06_console_meta(),
}


RESIDENTIAL_ALWAYS_STEP_KEYS: frozenset[str] = frozenset({"occupied", "cross_fault", "wash_w", "mist_w"})


def residential_step_keys(samples: list[dict[str, Any]]) -> list[str]:
    """Identify discrete switched electrical/digital trace keys for staircase holding."""
    if not samples:
        return []
    keys: list[str] = []
    for k in samples[0]:
        if k in RESIDENTIAL_ALWAYS_STEP_KEYS:
            keys.append(k)
        elif k == "dom_act_v":
            uniq = {float(s[k]) for s in samples}
            if uniq.issubset({0.0, 24.0}):
                keys.append(k)
    return keys


def residential_playback_markers(
    sid: str,
    x_key: str,
    fault_onset: float,
    samples: list[dict[str, Any]],
) -> dict[str, float]:
    """Derive monotonic in-bounds semantic event jump markers from residential trace samples."""
    if len(samples) < 2:
        raise SchemaValidationError(f"{sid}: trace_samples must have at least 2 points")
    start = float(samples[0][x_key])
    end = float(samples[-1][x_key])
    keys = set(samples[0].keys())
    raw_events: list[tuple[float, str]] = []

    def _first_where(pred: Any) -> float | None:
        for s in samples:
            if pred(s):
                return float(s[x_key])
        return None

    def _nearest_to(target: float, key: str) -> float:
        return float(min(samples, key=lambda s: abs(float(s[key]) - target))[x_key])

    if "cross_fault" in keys:
        t = _first_where(lambda s: float(s["cross_fault"]) >= 1.0)
        if t is not None:
            raw_events.append((t, "Cross-fault latch"))

    if "dom_act_v" in keys:
        t = _first_where(lambda s: float(s["dom_act_v"]) <= 0.5)
        if t is not None:
            if "fold_angle_deg" in keys:
                lbl = "STOW1 STO drop"
            elif "dom_act_v" in residential_step_keys(samples):
                lbl = "STO drop"
            else:
                lbl = "Bus 0 V"
            raw_events.append((t, lbl))

    if "psu_v" in keys:
        t = _first_where(lambda s: float(s["psu_v"]) <= 0.5)
        if t is not None:
            raw_events.append((t, "PSU bus 0 V"))

    for pwr_key in ("wash_w", "mist_w"):
        if pwr_key in keys and float(samples[0][pwr_key]) > 0.0:
            t = _first_where(lambda s, pk=pwr_key: float(s[pk]) <= 0.0)
            if t is not None:
                raw_events.append((t, "Thermal cutoff"))

    if "louver_deg" in keys:
        hi = max(float(s["louver_deg"]) for s in samples)
        lo = float(samples[0]["louver_deg"])
        t_mid = _nearest_to((lo + hi) / 2.0, "louver_deg")
        t_open = _first_where(lambda s: float(s["louver_deg"]) >= hi - 1e-6)
        raw_events.append((t_mid, "LOUV1 halfway"))
        if t_open is not None:
            raw_events.append((t_open, f"LOUV1 open {hi:.0f}°"))

    if "fold_angle_deg" in keys:
        hi = max(float(s["fold_angle_deg"]) for s in samples)
        t_mid = _nearest_to(hi / 2.0, "fold_angle_deg")
        t_full = _first_where(lambda s: float(s["fold_angle_deg"]) >= hi - 1e-6)
        raw_events.append((t_mid, "Fold halfway"))
        if t_full is not None:
            raw_events.append((t_full, f"Fold latch {hi:.0f}°"))

    drum_t = None
    if "drum_deg" in keys and float(samples[0]["drum_deg"]) > 0.0:
        drum_t = _first_where(lambda s: float(s["drum_deg"]) <= 0.0)

    deck_t = None
    if "deck_mps" in keys and float(samples[0]["deck_mps"]) > 0.0:
        deck_t = _first_where(lambda s: float(s["deck_mps"]) <= 0.0)

    if drum_t is not None and deck_t is not None and abs(drum_t - deck_t) < 1e-9:
        raw_events.append((drum_t, "Drum & deck stop"))
    else:
        if drum_t is not None:
            raw_events.append((drum_t, "Drum sealed 0°"))
        if deck_t is not None:
            raw_events.append((deck_t, "Deck stopped"))

    if "belt_mps" in keys and float(samples[0]["belt_mps"]) > 0.0:
        t = _first_where(lambda s: float(s["belt_mps"]) <= 0.0)
        if t is not None:
            raw_events.append((t, "Belt stopped"))

    if "pedal_n" in keys:
        peak = max(float(s["pedal_n"]) for s in samples)
        t_peak = _first_where(lambda s: float(s["pedal_n"]) >= peak - 1e-6)
        if t_peak is not None:
            raw_events.append((t_peak, f"{peak:.0f} N full load"))
            t_hold = _nearest_to((t_peak + end) / 2.0, x_key)
            if t_peak < t_hold < end:
                raw_events.append((t_hold, "Hold check"))

    if "eddy_temp_c" in keys:
        t_mid = _nearest_to((start + end) / 2.0, x_key)
        raw_events.append((t_mid, f"{round(t_mid / 60.0):.0f} min spin"))

    if not raw_events:
        t_mid = _nearest_to((start + end) / 2.0, x_key)
        raw_events.append((t_mid, "Mid-hold check"))

    raw_events.sort(key=lambda item: item[0])
    events: dict[str, float] = {}
    prev_t = fault_onset if fault_onset > start else start
    for t, label in raw_events:
        if not (prev_t < t < end):
            raise SchemaValidationError(
                f"{sid}: event {label!r} at {t} outside monotonic bounds ({prev_t}, {end})"
            )
        events[label] = t
        prev_t = t
    return events


def _build_safety_hil_catalog(root: Path) -> dict[str, Any]:
    raw = validate_hil_report(loads_strict_json(root / "machines" / "safety-hil-report.json"), root)
    scenarios_out: list[dict[str, Any]] = []
    for sc in raw.get("scenarios", []):
        sid = str(sc["scenario_id"])
        meta = HIL_CONSOLE_META[sid]
        samples = list(sc.get("trace_samples", []))
        if sc["machine_id"] == "d06":
            step_keys = [k for k in samples[0] if k not in CONTINUOUS_KEYS]
            events = playback_markers(sc["measured_sim_metrics"])
            channels = [dict(ch) for ch in meta["trace_channels"]]
        else:
            step_keys = residential_step_keys(samples)
            events = residential_playback_markers(
                sid, str(meta["trace_x_key"]), float(meta["fault_onset_x"]), samples
            )
            channels = [{**ch, "step": ch["key"] in step_keys} for ch in meta["trace_channels"]]
        scenarios_out.append(
            {
                "scenario_id": sid,
                "machine_id": str(sc["machine_id"]),
                "fmea_ref": str(sc["fmea_ref"]),
                "ctp_ref": str(sc["ctp_ref"]),
                "title": str(sc["title"]),
                "short_title": meta["short_title"],
                "fault_injected": str(sc["fault_injected"]),
                "expected_safe_behavior": str(sc["expected_safe_behavior"]),
                "measured_sim_metrics": dict(sc["measured_sim_metrics"]),
                "passed": bool(sc["passed"]),
                "hardware_status": "unmeasured",
                "highlight_parts": list(meta["highlight_parts"]),
                "fault_onset_x": float(meta["fault_onset_x"]),
                "trace_x_key": str(meta["trace_x_key"]),
                "trace_x_unit": str(meta["trace_x_unit"]),
                "trace_channels": channels,
                "trace_samples": samples,
                "step_keys": step_keys,
                "events": events,
            }
        )
    return {
        "tick_resolution_ms": int(raw["tick_resolution_ms"]),
        "scenario_count": int(raw["scenario_count"]),
        "passed_count": int(raw["passed_count"]),
        "overall_simulation_verdict": str(raw["overall_simulation_verdict"]),
        "hardware_status": "unmeasured",
        "scenarios": scenarios_out,
    }


def _build_printable_kit_catalog(root: Path) -> dict[str, Any]:
    pack = loads_strict_json(root / "machines" / "printable-stl-pack.json")
    parts_out: list[dict[str, Any]] = []
    for p in pack.get("parts", []):
        parts_out.append(
            {
                "part_name": str(p["part_name"]),
                "machine_id": str(p["machine_id"]),
                "title": str(p["title"]),
                "material": str(p["material"]),
                "qty_per_unit": int(p["qty_per_unit"]),
                "stl_path": str(p["stl_path"]),
                "triangle_count": int(p["triangle_count"]),
                "degenerate_triangle_count": int(p["degenerate_triangle_count"]),
                "connected_components": int(p["connected_components"]),
                "bounds_mm": dict(p["bounds_mm"]),
                "platter_offset_mm": list(p["platter_offset_mm"]),
                "print_profile": dict(p["print_profile"]),
                "purpose": str(p["purpose"]),
                "hardware_status": "unmeasured",
            }
        )
    return {
        "model_res_path": "res://assets/models/printable_stls_kit.glb",
        "fdm_build_volume_mm": list(pack["fdm_build_volume_mm"]),
        "part_count": int(pack["part_count"]),
        "total_triangles": int(pack["total_triangles"]),
        "hardware_status": "unmeasured",
        "fdm_vs_cnc_fit_note": (
            "D05 latch clevis note: d05_weight_interlock_latch_14mm (PETG-CF FDM prototype) is 14.0 mm thick "
            "and requires a +4.0 mm wider clevis spacer stack (>= 14.5 mm jaw) vs the 10.0 mm CNC POM-C DXF plate."
        ),
        "parts": parts_out,
    }


def build_godot_catalog(
    profiles: dict[str, dict[str, Any]],
    envelopes: dict[str, DogEnvelope],
    summary: dict[str, Any],
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Build self-contained res://data/catalog.json consumed by Godot 4.7.2."""
    root = repo_root or repo_root_from_module()
    summary_by_id = {row["machine_id"]: row for row in summary["machines"]}
    machines_out: list[dict[str, Any]] = []
    for mid in EXPECTED_MACHINE_IDS:
        p = profiles[mid]
        row = summary_by_id[mid]
        sub_bom = loads_strict_json(root / "machines" / mid / "sub-bom.json")
        safety = loads_strict_json(root / "machines" / mid / "safety-wiring.json")
        dxf_path = root / "machines" / mid / "dxf-pack.json"
        dxf_pack = loads_strict_json(dxf_path) if dxf_path.exists() else None

        machines_out.append(
            {
                "machine_id": mid,
                "code": p["code"],
                "display_name": p["display_name"],
                "short_name": p["short_name"],
                "summary": p["summary"],
                "model_res_path": f"res://assets/models/{mid}.glb",
                "home_fit_tier": row["home_fit_tier"],
                "track": row["track"],
                "tier_flags": row["tier_flags"],
                "doorway_pass": row["doorway_pass"],
                "doorway_min_mm": row["doorway_min_mm"],
                "deployed_footprint_mm": row["deployed_footprint_mm"],
                "deployed_area_m2": row["deployed_area_m2"],
                "estimated_mass_kg": row["estimated_mass_kg"],
                "overhead_moving_mass_kg": row["overhead_moving_mass_kg"],
                "estimated_noise_dba": row["estimated_noise_dba"],
                "electronics_required": row["electronics_required"],
                "power_class": row["power_class"],
                "odor_control_tier": row["odor_control_tier"],
                "negative_pressure_fan_cfm": row["negative_pressure_fan_cfm"],
                "carbon_bed_mass_kg": row["carbon_bed_mass_kg"],
                "waste_mechanism": p["odor_and_hygiene"]["waste_capture_mechanism"],
                "walking_mode": p["mechanics"]["walking_mode"],
                "max_belt_speed_mps": float(p["mechanics"]["max_belt_speed_mps"]),
                "canine_envelope": p["canine_envelope"],
                "dog_fit": row["dog_fit"],
                "supported_dog_sizes": row["supported_dog_sizes"],
                "safety_features": p["safety_architecture"]["passive_safety_features"],
                "explode_offsets_m": get_machine_explode_offsets_m(mid),
                "sim_tuning": p["sim_tuning"],
                "power_profile_w": dict(MACHINE_POWER_PROFILES_W[mid]),
                "part_inspector": _build_part_inspector(mid, p, sub_bom, safety, dxf_pack),
                "build_guide": _build_machine_build_guide(mid, root),
            }
        )

    rig_raw = validate_ctp_test_rig(root)
    rig_cad = rig_raw["rig_cad_summary"]
    ctp_test_rig = {
        "model_res_path": "res://assets/models/ctp_test_rig.glb",
        "portable_kit_mass_kg": float(rig_cad["portable_kit_mass_kg"]),
        "max_ballast_proof_mass_kg": float(rig_cad["max_ballast_proof_mass_kg"]),
        "funnel_capacity_ml": float(rig_cad["funnel_capacity_ml"]),
        "shroud_inner_opening_mm": float(rig_cad["shroud_inner_opening_mm"]),
        "deck_fit_verification": rig_raw["deck_fit_verification"],
        "gauge_blades_mm": rig_cad["gauge_blades_mm"],
        "gauge_geometry": rig_cad["gauge_geometry"],
        "fixtures": rig_raw["fixtures"],
        "ctp_protocol_matrix": rig_raw["ctp_protocol_matrix"],
        "hardware_status": "unmeasured",
    }

    return {
        "schema": GODOT_CATALOG_SCHEMA,
        "schema_version": 1,
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "dog_envelopes": {k: envelopes[k].to_dict() for k in ("small_8kg", "medium_22kg", "large_38kg")},
        "machines": machines_out,
        "ctp_test_rig": ctp_test_rig,
        "printable_kit": _build_printable_kit_catalog(root),
        "safety_hil": _build_safety_hil_catalog(root),
    }


def write_home_fit_artifacts(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    envelopes = load_dog_envelopes(root / "configs" / "dog_envelopes.json")
    summary = evaluate_home_fit(profiles, envelopes)
    validate_no_host_paths(summary, "home-fit-summary.json")
    validate_no_currency(summary, "home-fit-summary.json")

    write_json_clean(root / "machines" / "home-fit-summary.json", summary)
    md = render_home_fit_markdown(summary)
    (root / "docs").mkdir(parents=True, exist_ok=True)
    (root / "docs" / "HOME_FIT.md").write_text(md, encoding="utf-8")

    catalog = build_godot_catalog(profiles, envelopes, summary, repo_root=root)
    validate_no_host_paths(catalog, "godot/data/catalog.json")
    validate_no_currency(catalog, "godot/data/catalog.json")
    write_json_clean(root / "godot" / "data" / "catalog.json", catalog)
    return summary


def validate_home_fit_artifacts(repo_root: Path | None = None) -> dict[str, Any]:
    root = repo_root or repo_root_from_module()
    profiles = validate_all_profiles(root)
    envelopes = load_dog_envelopes(root / "configs" / "dog_envelopes.json")
    expected_summary = evaluate_home_fit(profiles, envelopes)
    expected_md = render_home_fit_markdown(expected_summary)
    expected_catalog = build_godot_catalog(profiles, envelopes, expected_summary, repo_root=root)

    summary_path = root / "machines" / "home-fit-summary.json"
    md_path = root / "docs" / "HOME_FIT.md"
    catalog_path = root / "godot" / "data" / "catalog.json"

    for p in (summary_path, md_path, catalog_path):
        if not p.exists():
            raise SchemaValidationError(f"missing generated artifact: {p.relative_to(root)}")

    actual_summary = loads_strict_json(summary_path)
    validate_status_boundary(actual_summary.get("status_boundary"), "machines/home-fit-summary.json")
    if actual_summary != expected_summary:
        raise SchemaValidationError(
            "machines/home-fit-summary.json is out of sync; run `python3 -m dog_machines.home_fit`"
        )

    actual_md = md_path.read_text(encoding="utf-8")
    if actual_md != expected_md:
        raise SchemaValidationError(
            "docs/HOME_FIT.md is out of sync; run `python3 -m dog_machines.home_fit`"
        )

    actual_catalog = loads_strict_json(catalog_path)
    validate_status_boundary(actual_catalog.get("status_boundary"), "godot/data/catalog.json")
    if actual_catalog != expected_catalog:
        raise SchemaValidationError(
            "godot/data/catalog.json is out of sync; run `python3 -m dog_machines.home_fit`"
        )

    return actual_summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or verify Home-Fit scorecard and Godot catalog."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify committed JSON/Markdown artifacts match profiles without modifying files.",
    )
    args = parser.parse_args(argv)
    if args.check:
        summary = validate_home_fit_artifacts()
        print(
            "Home-Fit & Godot catalog parity PASS: "
            f"Tier A={summary['tier_summary']['Tier A']}, "
            f"Tier B={summary['tier_summary']['Tier B']}, "
            f"Tier C={summary['tier_summary']['Tier C']}"
        )
    else:
        summary = write_home_fit_artifacts()
        print(
            "Generated machines/home-fit-summary.json, docs/HOME_FIT.md, and godot/data/catalog.json: "
            f"Tier A={summary['tier_summary']['Tier A']}, "
            f"Tier B={summary['tier_summary']['Tier B']}, "
            f"Tier C={summary['tier_summary']['Tier C']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
