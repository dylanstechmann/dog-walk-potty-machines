"""Zero-dependency two-track Residential Home-Fit & Odor/Safety scorecard generator."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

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
from dog_machines.scad_pipeline import get_machine_explode_offsets_m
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


def build_godot_catalog(
    profiles: dict[str, dict[str, Any]],
    envelopes: dict[str, DogEnvelope],
    summary: dict[str, Any],
) -> dict[str, Any]:
    """Build self-contained res://data/catalog.json consumed by Godot 4.7.2."""
    summary_by_id = {row["machine_id"]: row for row in summary["machines"]}
    machines_out: list[dict[str, Any]] = []
    for mid in EXPECTED_MACHINE_IDS:
        p = profiles[mid]
        row = summary_by_id[mid]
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
            }
        )
    return {
        "schema": GODOT_CATALOG_SCHEMA,
        "schema_version": 1,
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "dog_envelopes": {k: envelopes[k].to_dict() for k in ("small_8kg", "medium_22kg", "large_38kg")},
        "machines": machines_out,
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

    catalog = build_godot_catalog(profiles, envelopes, summary)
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
    expected_catalog = build_godot_catalog(profiles, envelopes, expected_summary)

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
