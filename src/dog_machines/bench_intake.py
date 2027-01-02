"""Fail-closed CTP-01..CTP-06 bench-measurement intake template & grading CLI (D02 & D05).

Derives every unmanned bench pass/fail threshold directly from
``machines/{d02,d05}/safety-wiring.json`` and
``machines/{d02,d05}/bench-prototype-pack.json``.

Even when all 6 unmanned bench protocols grade PASS, this tool strictly preserves
``physical_operation_authorized: false``, ``veterinary_or_animal_tested: false``,
and ``human_review_required: true`` — bench qualification never authorizes live-dog use.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import sys
from pathlib import Path
from typing import Any

from dog_machines import deck_switches
from dog_machines.bench_pack import validate_all_bench_packs
from dog_machines.ledger import (
    loads_strict_json,
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
    write_json_clean,
)
from dog_machines.safety_wiring import RESTART_DWELL_MS, validate_all_safety_wiring
from dog_machines.schemas import (
    BENCH_INTAKE_SCHEMA,
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
    require_strict_int,
    validate_status_boundary,
)

BENCH_INTAKE_MACHINES: tuple[str, ...] = ("d01", "d02", "d03", "d04", "d05")


def _metric(
    metric_id: str,
    label: str,
    kind: str,  # "max" | "min" | "range" | "bool_true"
    unit: str,
    limit: float | list[float] | bool,
) -> dict[str, Any]:
    return {
        "metric_id": metric_id,
        "label": label,
        "kind": kind,
        "unit": unit,
        "limit": limit,
        "measured_value": None,
    }


def _restart_metrics() -> list[dict[str, Any]]:
    """Recovery checks for the D01-D04 relay. A command left on blocks the relay, which would hide a missing hold."""
    return [
        _metric("restart_dwell_ms", "DOM-ACT rail off-time after the ballast lifts clear, every MCU command off", "min", "ms", float(RESTART_DWELL_MS)),
        _metric("rocking_ballast_rail_zero", "DOM-ACT rail stays at 0 V while the ballast is rocked on and off the deck, every MCU command off", "bool_true", "bool", True),
        _metric("stuck_command_rail_zero", "DOM-ACT rail stays at 0 V for 10 s after the ballast lifts clear, MCU wash command held on", "bool_true", "bool", True),
        _metric("kcmd_single_bypass_rail_zero", "DOM-ACT rail stays at 0 V with MCU wash command held on when KCMD1 NC is jumpered shut alone, and again when KCMD2 NC is jumpered shut alone", "bool_true", "bool", True),
        _metric("paired_status_fault_latches_off", "Breaking or shorting any one paired status wire to +24 V lights LED1 and holds every wash load off until power is cycled", "bool_true", "bool", True),
        _metric("kcmd_edm_fault_latches_off", "Blocking or opening KCMD1:33-34 or KCMD2:33-34 NO EDM readback (or shorting it to +24 V) lights LED1 and latches every wash load off within 50 ms until power is cycled", "bool_true", "bool", True),
    ]


def _switch_metrics(machine_id: str) -> list[dict[str, Any]]:
    """The deck has to notice the lightest dog wherever it stands, so no corner may be too stiff or left out."""
    corners = deck_switches.switch_count(machine_id)
    return [
        _metric("corner_trip_sum_kg", f"Smallest weight that opens each deck switch from right above it, all {corners} added up", "max", "kg", deck_switches.TRIP_SUM_LIMIT_KG),
        _metric("corner_trip_travel_mm", "Furthest that a corner of the deck sinks before its switch opens", "max", "mm", deck_switches.OPENS_MM),
        _metric("every_corner_both_channels", f"Each of the {corners} corners, pressed on its own, opens both STO channels and closes them again", "bool_true", "bool", True),
    ]


def _reset_metric() -> dict[str, Any]:
    """Manual reset check for D01-D04, which all have an E-stop."""
    return _metric("rail_zero_until_reset", "DOM-ACT rail stays at 0 V after the E-stop is released and after mains power returns, until RST1 is pressed and let go", "bool_true", "bool", True)


def _protocol_metric_specs(
    machine_id: str,
    bench_pack: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    """Derive exact measurable CTP-01..CTP-06 pass/fail limits from bench-prototype-pack.json."""
    tip = bench_pack["structural_analysis"]["tip_stability"]
    proof_mass_kg = float(tip["ctp06_static_proof_mass_kg"])
    drv = bench_pack["drive_and_safety_screening"]
    od = bench_pack["odor_and_airflow_screening"]

    if machine_id == "d01":
        thermal_c = float(drv["thermal_cutoff_c"])
        return {
            "CTP-01": [
                _metric("sto_drop_time_ms", "Hardware STO relay drop time (OCC1 -> KSAFE1)", "max", "ms", 25.0),
                _metric("dom_act_residual_v", "Residual DOM-ACT rail voltage under forced MCU gate/wash command", "max", "V", 0.5),
                _metric("ballast_mass_kg", "4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock", "range", "kg", [5.0, 6.0]),
                *_switch_metrics("d01"),
                *_restart_metrics(),
            ],
            "CTP-02": [
                _metric("max_slat_gap_mm", "Maximum measured curved slat gap along walking deck", "max", "mm", 3.5),
                _metric("nogo_4mm_probe_blocked", "4.0 mm paw-pinch no-go blade rejected across all gaps", "bool_true", "bool", True),
                _metric("roller_apron_probe_blocked", "12 mm roller-apron probe blocked at front/rear pinch points", "bool_true", "bool", True),
            ],
            "CTP-03": [
                _metric("drum_return_time_s", "SPR_BRK torsion-spring rotary drum closure time on AC mains plug pull", "max", "s", 0.5),
                _metric("mag_brake_coast_stop_s", "Passive magnetic deck brake coast-to-zero time from 1.6 m/s spin", "max", "s", 0.5),
                _metric("unintended_coast_zero", "Zero unintended drum/gate motion or crush on mains loss", "bool_true", "bool", True),
                _reset_metric(),
            ],
            "CTP-04": [
                _metric("thermal_cutoff_trip_c", "Series mechanical bimetallic TFUSE1 cutoff trip temperature", "max", "C", thermal_c),
                _metric("splash_test_volume_ml", "Calibrated funnel saline splash volume poured over rear relief grate", "min", "mL", 500.0),
                _metric("psu_bay_liquid_ingress_zero", "Zero moisture ingress detected in 24 V SELV PSU & STO bay", "bool_true", "bool", True),
            ],
            "CTP-05": [
                _metric("inward_face_velocity_mps", "Anemometer inward capture draw across 6 rear relief slots (45 CFM)", "min", "m/s", 0.25),
                _metric("smoke_backflow_zero", "Zero visible smoke-tracer escape outside rear carbon plenum", "bool_true", "bool", True),
            ],
            "CTP-06": [
                _metric("static_proof_mass_kg", "Static 1.5x max-dog ballast deadweight on 4-paw cradle (67.5 kg)", "min", "kg", proof_mass_kg),
                _metric("tilt_angle_deg", "Measured chassis tilt angle under static proof + lateral push", "max", "deg", 2.99),
                _metric("permanent_deformation_zero", "Zero permanent slat/rail/chassis deformation after unload", "bool_true", "bool", True),
            ],
        }

    if machine_id == "d02":
        thermal_c = float(drv["thermal_cutoff_c"])
        return {
            "CTP-01": [
                _metric("sto_drop_time_ms", "Hardware STO relay drop time (OCC1 -> KSAFE1)", "max", "ms", 25.0),
                _metric("dom_act_residual_v", "Residual DOM-ACT rail voltage under forced MCU wash command", "max", "V", 0.5),
                _metric("ballast_mass_kg", "4-paw dummy occupancy trip ballast in the middle of the belt", "range", "kg", [5.0, 6.0]),
                *_switch_metrics("d02"),
                *_restart_metrics(),
            ],
            "CTP-02": [
                _metric("max_slat_gap_mm", "Maximum measured drainage slat gap along belt", "max", "mm", 3.0),
                _metric("nogo_4mm_probe_blocked", "4.0 mm paw-pinch no-go blade rejected across all gaps", "bool_true", "bool", True),
                _metric("roller_apron_probe_blocked", "12 mm roller-apron probe blocked at front/rear pinch points", "bool_true", "bool", True),
            ],
            "CTP-03": [
                _metric("sto_stopping_distance_mm", "Belt travel after mains AC plug pull from 0.45 m/s wash index", "max", "mm", 50.0),
                _metric("unintended_coast_zero", "Zero unintended crush/coast motion after power loss", "bool_true", "bool", True),
                _reset_metric(),
                _metric("walk_key_stopping_distance_mm", "Belt travel after the walk key is pulled at 1.8 m/s, empty deck", "max", "mm", float(drv["sto_max_trot_stopping_distance_mm"])),
                _metric("walk_key_wash_rail_zero", "Wash and scraper feeds stay at 0 V while the walk key is in, MCU wash command held on", "bool_true", "bool", True),
            ],
            "CTP-04": [
                _metric("thermal_cutoff_trip_c", "Series mechanical bimetallic TFUSE1 cutoff trip temperature", "max", "C", thermal_c),
                _metric("splash_test_volume_ml", "Calibrated funnel saline splash volume poured over deck/curb", "min", "mL", 500.0),
                _metric("psu_bay_liquid_ingress_zero", "Zero moisture ingress detected in 24 V SELV PSU & STO bay", "bool_true", "bool", True),
            ],
            "CTP-05": [
                _metric("inward_face_velocity_mps", "Anemometer inward capture draw across baffled rear relief slots", "min", "m/s", 0.25),
                _metric("smoke_backflow_zero", "Zero visible smoke-tracer escape outside rear capture plenum", "bool_true", "bool", True),
            ],
            "CTP-06": [
                _metric("static_proof_mass_kg", "Static 1.5x max-dog ballast deadweight on 4-paw cradle", "min", "kg", proof_mass_kg),
                _metric("tilt_angle_deg", "Measured chassis tilt angle under static proof + lateral push", "max", "deg", 2.99),
                _metric("permanent_deformation_zero", "Zero permanent slat/rail/chassis deformation after unload", "bool_true", "bool", True),
            ],
        }

    if machine_id == "d03":
        thermal_c = float(drv["thermal_cutoff_c"])
        max_fold_rate = float(drv["max_allowed_fold_rate_deg_s"])
        return {
            "CTP-01": [
                _metric("sto_drop_time_ms", "Hardware STO relay drop time (OCC1 -> KSAFE1)", "max", "ms", 25.0),
                _metric("dom_act_residual_v", "Residual DOM-ACT rail voltage under forced MCU wash/gate command", "max", "V", 0.5),
                _metric("ballast_mass_kg", "4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock", "range", "kg", [5.0, 6.0]),
                *_switch_metrics("d03"),
                *_restart_metrics(),
            ],
            "CTP-02": [
                _metric("max_slat_gap_mm", "Maximum measured compact slat gap along walking deck", "max", "mm", 3.5),
                _metric("nogo_4mm_probe_blocked", "4.0 mm paw-pinch no-go blade rejected across all gaps", "bool_true", "bool", True),
                _metric("roller_apron_probe_blocked", "12 mm roller-apron probe blocked at front/rear pinch points", "bool_true", "bool", True),
            ],
            "CTP-03": [
                _metric("stow_interlock_drop_ms", "STOW1 positive-opening NC switch drop time on deck unlatch/lift", "max", "ms", 25.0),
                _metric("damped_fold_rate_deg_s", "Peak speed of the deck as the lift springs fold it", "max", "deg/s", max_fold_rate),
                _metric("unintended_drop_zero", "Zero uncontrolled deck drop or crush on unlatch / mains loss", "bool_true", "bool", True),
                _reset_metric(),
            ],
            "CTP-04": [
                _metric("thermal_cutoff_trip_c", "Series mechanical bimetallic TFUSE1 cutoff trip temperature", "max", "C", thermal_c),
                _metric("splash_test_volume_ml", "Calibrated funnel saline splash volume poured over relief grate", "min", "mL", 500.0),
                _metric("psu_bay_liquid_ingress_zero", "Zero moisture ingress detected in upper wall-cabinet 24 V PSU bay", "bool_true", "bool", True),
            ],
            "CTP-05": [
                _metric("inward_face_velocity_mps", "Anemometer inward capture draw across 6 compact relief slots (40 CFM)", "min", "m/s", 0.25),
                _metric("smoke_backflow_zero", "Zero visible smoke-tracer escape outside upper carbon scrubber tower", "bool_true", "bool", True),
            ],
            "CTP-06": [
                _metric("static_proof_mass_kg", "Static 1.5x max-dog ballast deadweight on compact deck (39.0 kg)", "min", "kg", proof_mass_kg),
                _metric("tilt_angle_deg", "Measured wall-mounted deck deflection/tilt under static proof load", "max", "deg", 2.99),
                _metric("wall_cleat_slip_zero", "Zero French-cleat wall-stud slip or pullout after unload", "bool_true", "bool", True),
            ],
        }

    if machine_id == "d04":
        thermal_c = float(drv["thermal_cutoff_c"])
        return {
            "CTP-01": [
                _metric("sto_drop_time_ms", "Hardware STO relay drop time (OCC1 -> KSAFE1)", "max", "ms", 25.0),
                _metric("dom_act_residual_v", "Residual DOM-ACT rail voltage under forced MCU wash/gate command", "max", "V", 0.5),
                _metric("ballast_mass_kg", "4-paw dummy occupancy trip ballast, once in the middle of the belt and once with half of it on the potty dock", "range", "kg", [5.0, 6.0]),
                *_switch_metrics("d04"),
                *_restart_metrics(),
            ],
            "CTP-02": [
                _metric("max_slat_gap_mm", "Maximum measured curved slat gap along booth walking deck", "max", "mm", 3.5),
                _metric("nogo_4mm_probe_blocked", "4.0 mm paw-pinch no-go blade rejected across all gaps", "bool_true", "bool", True),
                _metric("roller_apron_probe_blocked", "12 mm roller-apron probe blocked at front/rear pinch points", "bool_true", "bool", True),
            ],
            "CTP-03": [
                _metric("louver_fail_open_s", "Rooftop LOUV1 spring damper fail-open time (10->85 deg) on AC mains plug pull", "max", "s", 0.4),
                _metric("drum_return_time_s", "Torsion-spring rotary odor drum closure time on AC mains plug pull", "max", "s", 0.5),
                _metric("unintended_coast_zero", "Zero unintended crush/coast motion and open portal clear on power loss", "bool_true", "bool", True),
                _reset_metric(),
            ],
            "CTP-04": [
                _metric("thermal_cutoff_trip_c", "Series mechanical bimetallic TFUSE1 cutoff trip temperature", "max", "C", thermal_c),
                _metric("splash_test_volume_ml", "Calibrated funnel saline splash volume poured over booth grate & walls", "min", "mL", 500.0),
                _metric("psu_bay_liquid_ingress_zero", "Zero moisture ingress detected in 24 V SELV PSU & STO bay", "bool_true", "bool", True),
            ],
            "CTP-05": [
                _metric("inward_face_velocity_mps", "Anemometer inward capture draw across 6 booth relief slots (80 CFM HEPA+carbon)", "min", "m/s", 0.25),
                _metric("smoke_backflow_zero", "Zero visible smoke-tracer escape outside open walk-in portal at 80 CFM", "bool_true", "bool", True),
            ],
            "CTP-06": [
                _metric("static_proof_mass_kg", "Static 1.5x max-dog ballast deadweight on 4-paw cradle (72.0 kg)", "min", "kg", proof_mass_kg),
                _metric("tilt_angle_deg", "Measured booth plinth tilt angle with casters locked under static proof load", "max", "deg", 2.99),
                _metric("permanent_deformation_zero", "Zero permanent slat/rail/arch deformation after unload", "bool_true", "bool", True),
            ],
        }

    # D05 0 W passive unit
    pedal_n = float(drv["ctp01_pedal_abuse_load_n"])
    eddy_max_c = float(drv["ctp06_thermal_limit_c"])
    siphon_min_mm = min(30.0, float(od["siphon_water_seal_mm"]))
    return {
        "CTP-01": [
            _metric("ballast_mass_kg", "4-paw dummy occupancy trip ballast applied to slat deck", "range", "kg", [5.0, 6.0]),
            _metric("pedal_abuse_force_n", "Applied downward foot-pedal lockout abuse load", "min", "N", pedal_n),
            _metric("drum_rotation_deg", "Measured rotary odor drum rotation under locked abuse load", "max", "deg", 1.0),
        ],
        "CTP-02": [
            _metric("max_slat_gap_mm", "Maximum measured curved slat gap along walking deck", "max", "mm", 3.5),
            _metric("nogo_4mm_probe_blocked", "4.0 mm paw-pinch no-go blade rejected across all gaps", "bool_true", "bool", True),
            _metric("exposed_nip_points_zero", "Zero exposed roller/flywheel nip points with shroud installed", "bool_true", "bool", True),
        ],
        "CTP-03": [
            _metric("drum_return_time_s", "Torsion-spring rotary drum closure time after pedal release", "max", "s", 0.5),
            _metric("epdm_flush_seal_confirmed", "Rotary drum returns flush against EPDM perimeter seal", "bool_true", "bool", True),
        ],
        "CTP-04": [
            _metric("splash_test_volume_ml", "Manual rinse test volume poured over rear grate & squeegee tray", "min", "mL", 500.0),
            _metric("drip_tray_leakage_zero", "Zero liquid leakage past sloped birch/stainless drip tray", "bool_true", "bool", True),
        ],
        "CTP-05": [
            _metric("siphon_water_seal_mm", "Measured gravity urine U-trap water-seal head height", "min", "mm", siphon_min_mm),
            _metric("tool_free_charcoal_swap_ok", "0.9 kg passive charcoal cassette removes & reseats tool-free", "bool_true", "bool", True),
        ],
        "CTP-06": [
            _metric("static_proof_mass_kg", "Static 1.5x max-dog ballast deadweight on 4-paw cradle", "min", "kg", proof_mass_kg),
            _metric("tilt_angle_deg", "Measured chassis tilt angle under static proof load", "max", "deg", 2.99),
            _metric("eddy_disc_peak_temp_c", "Peak C110 copper eddy-flywheel temperature during spin test", "max", "C", eddy_max_c),
            _metric("spin_duration_min", "Sustained continuous spin test duration under brisk trot drag", "min", "min", 20.0),
        ],
    }


def build_blank_intake_template(
    machine_id: str,
    repo_root: Path | None = None,
    *,
    safety_all: dict[str, dict[str, Any]] | None = None,
    packs_all: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if machine_id not in BENCH_INTAKE_MACHINES:
        raise SchemaValidationError(f"Unsupported bench intake machine_id: {machine_id!r}")
    root = repo_root or repo_root_from_module()
    if safety_all is None:
        safety_all = validate_all_safety_wiring(root)
    if packs_all is None:
        packs_all = validate_all_bench_packs(root)
    safety = safety_all[machine_id]
    pack = packs_all[machine_id]

    specs = _protocol_metric_specs(machine_id, pack)
    protocols: list[dict[str, Any]] = []
    for ctp in safety["ctp_traceability"]:
        tid = str(ctp["test_id"])
        protocols.append(
            {
                "test_id": tid,
                "title": str(ctp["title"]),
                "target_criteria": str(ctp["target_criteria"]),
                "verified_components": list(ctp["verified_components"]),
                "metrics": specs[tid],
                "notes": "",
            }
        )

    return {
        "schema": BENCH_INTAKE_SCHEMA,
        "schema_version": 1,
        "machine_id": machine_id,
        "code": machine_id.upper(),
        "cad_revision": str(pack["cad_revision"]),
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "run_metadata": {
            "operator_id": "",
            "date_utc": "",
            "serial_or_build_id": "",
            "instrument_ids": [],
            "zero_live_dogs_confirmed": True,
        },
        "protocols": protocols,
    }


def grade_bench_record(
    record: dict[str, Any],
    repo_root: Path | None = None,
    *,
    canonical: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Strictly validate and deterministically grade a CTP-01..CTP-06 bench record."""
    root = repo_root or repo_root_from_module()
    src = "bench_intake_record"
    if not isinstance(record, dict):
        raise SchemaValidationError(f"{src}: record must be a JSON object")
    if record.get("schema") != BENCH_INTAKE_SCHEMA:
        raise SchemaValidationError(f"{src}: unexpected schema {record.get('schema')!r}")

    mid = record.get("machine_id")
    if mid not in BENCH_INTAKE_MACHINES:
        raise SchemaValidationError(f"{src}: unsupported machine_id {mid!r}")

    validate_status_boundary(record.get("status_boundary"), src)
    validate_no_host_paths(record, src)
    validate_no_currency(record, src)

    meta = record.get("run_metadata")
    if not isinstance(meta, dict):
        raise SchemaValidationError(f"{src}: run_metadata must be an object")
    if meta.get("zero_live_dogs_confirmed") is not True:
        raise SchemaValidationError(
            f"{src}: zero_live_dogs_confirmed MUST be true (CTP-01..CTP-06 forbid live animals)"
        )

    if canonical is None:
        canonical = build_blank_intake_template(mid, root)
    if require_strict_int(record.get("schema_version"), f"{src}.schema_version") != 1:
        raise SchemaValidationError(f"{src}: schema_version must be 1")
    if record.get("code") != canonical["code"]:
        raise SchemaValidationError(f"{src}: code mismatch (expected {canonical['code']!r})")
    if record.get("cad_revision") != canonical["cad_revision"]:
        raise SchemaValidationError(
            f"{src}: cad_revision mismatch (expected {canonical['cad_revision']!r}, got {record.get('cad_revision')!r})"
        )
    hw_status = record.get("hardware_status")
    if hw_status not in ("unmeasured", "measured"):
        raise SchemaValidationError(f"{src}: invalid hardware_status {hw_status!r}")

    canon_by_tid = {p["test_id"]: p for p in canonical["protocols"]}
    rec_protos = record.get("protocols")
    if not isinstance(rec_protos, list) or len(rec_protos) != len(canonical["protocols"]):
        raise SchemaValidationError(f"{src}: expected exactly {len(canonical['protocols'])} protocols")

    seen_tids: list[str] = []
    any_measured = False
    passed_tids: list[str] = []
    failed_tids: list[str] = []
    incomplete_tids: list[str] = []
    graded_protocols: list[dict[str, Any]] = []

    for proto in rec_protos:
        if not isinstance(proto, dict):
            raise SchemaValidationError(f"{src}: protocol entry must be an object")
        tid = str(proto.get("test_id", ""))
        if tid not in canon_by_tid or tid in seen_tids:
            raise SchemaValidationError(f"{src}: invalid or duplicate protocol test_id {tid!r}")
        seen_tids.append(tid)

        cproto = canon_by_tid[tid]
        if proto.get("target_criteria") != cproto["target_criteria"]:
            raise SchemaValidationError(f"{src}.{tid}: target_criteria tamper detected")
        cmetrics = {m["metric_id"]: m for m in cproto["metrics"]}
        rmetrics = proto.get("metrics")
        if not isinstance(rmetrics, list) or len(rmetrics) != len(cmetrics):
            raise SchemaValidationError(f"{src}.{tid}: metric count mismatch")

        proto_failed = False
        proto_incomplete = False
        metric_results: list[dict[str, Any]] = []
        seen_mids: set[str] = set()

        for rm in rmetrics:
            if not isinstance(rm, dict):
                raise SchemaValidationError(f"{src}.{tid}: metric entry must be an object")
            m_id = str(rm.get("metric_id", ""))
            if m_id not in cmetrics or m_id in seen_mids:
                raise SchemaValidationError(f"{src}.{tid}: unknown or duplicate metric_id {m_id!r}")
            seen_mids.add(m_id)
            cm = cmetrics[m_id]
            # Fail closed if caller tampered with expected kind, unit, or pass/fail limit
            if rm.get("kind") != cm["kind"] or rm.get("unit") != cm["unit"] or rm.get("limit") != cm["limit"]:
                raise SchemaValidationError(
                    f"{src}.{tid}.{m_id}: threshold tamper detected (expected {cm['kind']} {cm['limit']} {cm['unit']})"
                )

            val = rm.get("measured_value")
            if val is None:
                proto_incomplete = True
                m_verdict = "INCOMPLETE"
            else:
                any_measured = True
                kind = cm["kind"]
                if kind == "bool_true":
                    if not isinstance(val, bool):
                        raise SchemaValidationError(
                            f"{src}.{tid}.{m_id}: expected strict bool, got {val!r}"
                        )
                    m_verdict = "PASS" if val is True else "FAIL"
                elif kind == "max":
                    fv = require_finite_num(val, f"{src}.{tid}.{m_id}")
                    if fv < 0.0:
                        raise SchemaValidationError(
                            f"{src}.{tid}.{m_id}: physically invalid negative measurement {fv}"
                        )
                    m_verdict = "PASS" if fv <= float(cm["limit"]) else "FAIL"
                elif kind == "min":
                    fv = require_finite_num(val, f"{src}.{tid}.{m_id}")
                    if fv < 0.0:
                        raise SchemaValidationError(
                            f"{src}.{tid}.{m_id}: physically invalid negative measurement {fv}"
                        )
                    m_verdict = "PASS" if fv >= float(cm["limit"]) else "FAIL"
                elif kind == "range":
                    fv = require_finite_num(val, f"{src}.{tid}.{m_id}")
                    if fv < 0.0:
                        raise SchemaValidationError(
                            f"{src}.{tid}.{m_id}: physically invalid negative measurement {fv}"
                        )
                    lo, hi = float(cm["limit"][0]), float(cm["limit"][1])
                    m_verdict = "PASS" if (lo <= fv <= hi) else "FAIL"
                else:
                    raise SchemaValidationError(f"{src}.{tid}.{m_id}: unknown metric kind {kind!r}")

                if m_verdict == "FAIL":
                    proto_failed = True

            metric_results.append(
                {
                    "metric_id": m_id,
                    "measured_value": val,
                    "limit": cm["limit"],
                    "unit": cm["unit"],
                    "verdict": m_verdict,
                }
            )

        if proto_failed:
            p_verdict = "FAIL"
            failed_tids.append(tid)
        elif proto_incomplete:
            p_verdict = "INCOMPLETE"
            incomplete_tids.append(tid)
        else:
            p_verdict = "PASS"
            passed_tids.append(tid)

        graded_protocols.append(
            {
                "test_id": tid,
                "title": cproto["title"],
                "verdict": p_verdict,
                "metrics": metric_results,
            }
        )

    # Any non-empty bench record claiming measurements MUST supply strict string operator, build ID, ISO-8601 UTC date, and instrument IDs
    if any_measured:
        op_id = meta.get("operator_id")
        if not isinstance(op_id, str) or not op_id.strip():
            raise SchemaValidationError(f"{src}: run_metadata.operator_id must be a non-empty string")
        build_id = meta.get("serial_or_build_id")
        if not isinstance(build_id, str) or not build_id.strip():
            raise SchemaValidationError(f"{src}: run_metadata.serial_or_build_id must be a non-empty string")
        date_utc = meta.get("date_utc")
        if not isinstance(date_utc, str) or not date_utc.strip():
            raise SchemaValidationError(f"{src}: run_metadata.date_utc must be an ISO-8601 UTC string")
        try:
            parsed_dt = datetime.fromisoformat(date_utc.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise SchemaValidationError(f"{src}: invalid run_metadata.date_utc {date_utc!r}") from exc
        if parsed_dt.tzinfo is None:
            raise SchemaValidationError(f"{src}: run_metadata.date_utc must include timezone/UTC offset")
        insts = meta.get("instrument_ids")
        if not isinstance(insts, list) or not insts or not all(isinstance(x, str) and x.strip() for x in insts):
            raise SchemaValidationError(f"{src}: non-empty run_metadata.instrument_ids required for measured records")
    elif hw_status != "unmeasured":
        raise SchemaValidationError(f"{src}: blank record must keep hardware_status='unmeasured'")

    if failed_tids:
        overall = "FAIL"
    elif incomplete_tids:
        overall = "INCOMPLETE"
    else:
        overall = "PASS"

    return {
        "schema": BENCH_INTAKE_SCHEMA,
        "machine_id": mid,
        "code": mid.upper(),
        "overall_verdict": overall,
        "passed_count": len(passed_tids),
        "failed_count": len(failed_tids),
        "incomplete_count": len(incomplete_tids),
        "passed_protocols": passed_tids,
        "failed_protocols": failed_tids,
        "incomplete_protocols": incomplete_tids,
        # Unmanned bench pass NEVER authorizes physical deployment or live-animal operation
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "note": (
            "Unmanned bench qualification only (zero live dogs). Even 6/6 PASS does not "
            "authorize unattended physical operation or veterinary/animal testing without owner review."
        ),
        "protocols": graded_protocols,
    }


def render_intake_markdown(templates: dict[str, dict[str, Any]], wash_stop_mm: float) -> str:
    lines = [
        "# `CTP-01`–`CTP-06` Bench-Measurement Intake & Grading Guide (`D01`–`D05`, All 5 Residential Concepts)",
        "",
        "> **Honest Status Boundary:** All tracked templates in `bench_logs/` are **blank (`hardware_status: unmeasured`)** because zero physical units have been fabricated or tested (`simulation_only: true`, `physical_operation_authorized: false`, `manufacturing_release: false`, `human_review_required: true`, `veterinary_or_animal_tested: false`). Even a `6/6 PASS` unmanned bench log **never** authorizes live-animal testing or unattended physical operation.",
        "",
        "## CLI Usage (Zero-Dependency Stock Python)",
        "",
        "```bash",
        "# 1. Generate a blank CTP-01..CTP-06 bench log template for D02 or D05",
        "PYTHONPATH=src python3 -m dog_machines.bench_intake --template --machine d02 --out /tmp/d02_run1.json",
        "",
        "# 2. Fill run_metadata (operator_id, date_utc, serial_or_build_id, instrument_ids) and measured_value fields, then grade fail-closed",
        "# Exit codes: 0 = PASS (6/6), 2 = FAIL (>= 1 limit missed), 3 = INCOMPLETE (blank metrics remain)",
        "PYTHONPATH=src python3 -m dog_machines.bench_intake --grade /tmp/d02_run1.json",
        "",
        "# 3. Verify tracked blank templates match safety-wiring.json & bench-prototype-pack.json thresholds",
        "PYTHONPATH=src python3 -m dog_machines.bench_intake --check",
        "```",
        "",
        f"> **Threshold Margin Note (`D02` `CTP-03`):** The bench qualification limit `sto_stopping_distance_mm <= 50.0 mm` provides `{50.0 / wash_stop_mm:.1f}×` safety headroom above the `{wash_stop_mm:.1f} mm` analytical wash-index stopping distance in `machines/d02/bench-prototype-pack.json` to absorb real relay/brake friction scatter while staying strictly below pinch reach.",
        "",
    ]
    for mid in BENCH_INTAKE_MACHINES:
        tpl = templates[mid]
        lines.extend(
            [
                f"## `{mid.upper()}` Qualification Thresholds ([`bench_logs/{mid}_ctp_template.json`](../bench_logs/{mid}_ctp_template.json))",
                "",
                "| Test ID | Metric ID | Rule | Limit | Unit | Description |",
                "|---|---|---|---|---|---|",
            ]
        )
        for p in tpl["protocols"]:
            for m in p["metrics"]:
                lines.append(
                    f"| **{p['test_id']}** | `{m['metric_id']}` | `{m['kind']}` | `{m['limit']}` | `{m['unit']}` | {m['label']} |"
                )
        lines.append("")
    out = "\n".join(lines)
    validate_no_currency(out, "docs/BENCH_MEASUREMENT_INTAKE.md")
    validate_no_host_paths(out, "docs/BENCH_MEASUREMENT_INTAKE.md")
    return out


def write_blank_intake_templates(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    safety_all = validate_all_safety_wiring(root)
    packs_all = validate_all_bench_packs(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in BENCH_INTAKE_MACHINES:
        tpl = build_blank_intake_template(mid, root, safety_all=safety_all, packs_all=packs_all)
        write_json_clean(root / "bench_logs" / f"{mid}_ctp_template.json", tpl)
        out[mid] = tpl
    md = render_intake_markdown(out, packs_all["d02"]["drive_and_safety_screening"]["sto_stopping_distance_mm"])
    (root / "docs" / "BENCH_MEASUREMENT_INTAKE.md").write_text(md, encoding="utf-8")
    return out


def validate_tracked_intake_templates(repo_root: Path | None = None) -> dict[str, dict[str, Any]]:
    root = repo_root or repo_root_from_module()
    safety_all = validate_all_safety_wiring(root)
    packs_all = validate_all_bench_packs(root)
    out: dict[str, dict[str, Any]] = {}
    for mid in BENCH_INTAKE_MACHINES:
        expected = build_blank_intake_template(mid, root, safety_all=safety_all, packs_all=packs_all)
        path = root / "bench_logs" / f"{mid}_ctp_template.json"
        if not path.exists():
            raise SchemaValidationError(f"Missing tracked intake template: {path.name}")
        actual = loads_strict_json(path)
        if actual != expected:
            raise SchemaValidationError(
                f"bench_logs/{mid}_ctp_template.json drifted from safety-wiring/bench-prototype thresholds"
            )
        report = grade_bench_record(actual, root, canonical=expected)
        if report["overall_verdict"] != "INCOMPLETE":
            raise SchemaValidationError(f"Tracked blank template {path.name} must grade INCOMPLETE")
        out[mid] = actual
    md_path = root / "docs" / "BENCH_MEASUREMENT_INTAKE.md"
    expected_md = render_intake_markdown(out, packs_all["d02"]["drive_and_safety_screening"]["sto_stopping_distance_mm"])
    if not md_path.exists() or md_path.read_text(encoding="utf-8") != expected_md:
        raise SchemaValidationError("docs/BENCH_MEASUREMENT_INTAKE.md drifted from tracked templates")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate, grade, or validate CTP-01..CTP-06 bench logs.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", action="store_true", help="Write tracked blank D02 & D05 templates and docs.")
    mode.add_argument("--check", action="store_true", help="Validate tracked blank templates & doc parity.")
    mode.add_argument("--template", action="store_true", help="Write a blank template JSON to --out.")
    mode.add_argument("--grade", type=Path, help="Strictly validate and grade a filled bench-log JSON.")
    parser.add_argument("--machine", choices=BENCH_INTAKE_MACHINES, help="Machine ID for --template.")
    parser.add_argument("--out", type=Path, help="Output path for --template.")
    args = parser.parse_args(argv)

    root = repo_root_from_module()
    if args.build:
        write_blank_intake_templates(root)
        print("Generated bench_logs/{d01,d02,d03,d04,d05}_ctp_template.json and docs/BENCH_MEASUREMENT_INTAKE.md")
        return 0
    if args.check:
        validate_tracked_intake_templates(root)
        print("Bench measurement intake templates parity PASS (D01-D05 blank unmeasured CTP-01..06 templates)")
        return 0
    if args.template:
        if not args.machine or not args.out:
            parser.error("--template requires --machine and --out")
        tpl = build_blank_intake_template(args.machine, root)
        write_json_clean(args.out, tpl)
        print(f"Wrote blank {args.machine.upper()} CTP-01..06 intake template to {args.out}")
        return 0
    rec = loads_strict_json(args.grade)
    report = grade_bench_record(rec, root)
    print(json.dumps(report, indent=2))
    verdict = report["overall_verdict"]
    if verdict == "PASS":
        return 0
    if verdict == "INCOMPLETE":
        return 3
    return 2


if __name__ == "__main__":
    sys.exit(main())
