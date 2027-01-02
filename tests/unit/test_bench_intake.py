"""Unit tests for the fail-closed CTP-01..CTP-06 bench-measurement intake & grading CLI."""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

from dog_machines.bench_intake import (
    BENCH_INTAKE_MACHINES,
    build_blank_intake_template,
    grade_bench_record,
    validate_tracked_intake_templates,
)
from dog_machines.bench_pack import validate_all_bench_packs
from dog_machines.safety_wiring import validate_all_safety_wiring
from dog_machines.schemas import BENCH_INTAKE_SCHEMA, SchemaValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]


def _make_passing_d01_record(template: dict | None = None) -> dict:
    rec = copy.deepcopy(template) if template is not None else build_blank_intake_template("d01", REPO_ROOT)
    rec["run_metadata"] = {
        "operator_id": "bench_op_01",
        "date_utc": "2026-12-23T11:45:00Z",
        "serial_or_build_id": "D01-REVC-PROTO-001",
        "instrument_ids": ["SCOPE-01", "THERMO-K-02", "ANEMO-03", "SCALE-04"],
        "zero_live_dogs_confirmed": True,
    }
    vals = {
        "CTP-01": {"sto_drop_time_ms": 14.0, "dom_act_residual_v": 0.0, "ballast_mass_kg": 5.0,
                   "corner_trip_sum_kg": 4.1, "corner_trip_travel_mm": 0.8, "every_corner_both_channels": True,
                   "restart_dwell_ms": 1004.0, "rocking_ballast_rail_zero": True, "stuck_command_rail_zero": True,
                   "kcmd_single_bypass_rail_zero": True, "kcmd_edm_fault_latches_off": True, "paired_status_fault_latches_off": True},
        "CTP-02": {"max_slat_gap_mm": 3.4, "nogo_4mm_probe_blocked": True, "roller_apron_probe_blocked": True},
        "CTP-03": {"drum_return_time_s": 0.34, "mag_brake_coast_stop_s": 0.28, "unintended_coast_zero": True,
                   "rail_zero_until_reset": True},
        "CTP-04": {"thermal_cutoff_trip_c": 39.6, "splash_test_volume_ml": 520.0, "psu_bay_liquid_ingress_zero": True},
        "CTP-05": {"inward_face_velocity_mps": 0.31, "smoke_backflow_zero": True},
        "CTP-06": {"static_proof_mass_kg": 67.5, "tilt_angle_deg": 0.9, "permanent_deformation_zero": True},
    }
    for entry in rec["protocols"]:
        for m in entry["metrics"]:
            m["measured_value"] = vals[entry["test_id"]][m["metric_id"]]
    return rec


def _make_passing_d02_record(template: dict | None = None) -> dict:
    rec = copy.deepcopy(template) if template is not None else build_blank_intake_template("d02", REPO_ROOT)
    rec["run_metadata"] = {
        "operator_id": "bench_op_01",
        "date_utc": "2026-12-23T12:00:00Z",
        "serial_or_build_id": "D02-REVB-PROTO-001",
        "instrument_ids": ["SCOPE-01", "THERMO-K-02", "ANEMO-03", "SCALE-04"],
        "zero_live_dogs_confirmed": True,
    }
    vals = {
        "CTP-01": {"sto_drop_time_ms": 18.4, "dom_act_residual_v": 0.0, "ballast_mass_kg": 5.0,
                   "corner_trip_sum_kg": 4.1, "corner_trip_travel_mm": 0.8, "every_corner_both_channels": True,
                   "restart_dwell_ms": 1004.0, "rocking_ballast_rail_zero": True, "stuck_command_rail_zero": True,
                   "kcmd_single_bypass_rail_zero": True, "kcmd_edm_fault_latches_off": True, "paired_status_fault_latches_off": True},
        "CTP-02": {"max_slat_gap_mm": 2.9, "nogo_4mm_probe_blocked": True, "roller_apron_probe_blocked": True},
        "CTP-03": {"sto_stopping_distance_mm": 22.0, "unintended_coast_zero": True, "rail_zero_until_reset": True,
                   "walk_key_stopping_distance_mm": 212.0, "walk_key_wash_rail_zero": True},
        "CTP-04": {"thermal_cutoff_trip_c": 39.2, "splash_test_volume_ml": 520.0, "psu_bay_liquid_ingress_zero": True},
        "CTP-05": {"inward_face_velocity_mps": 0.44, "smoke_backflow_zero": True},
        "CTP-06": {"static_proof_mass_kg": 67.5, "tilt_angle_deg": 0.8, "permanent_deformation_zero": True},
    }
    for entry in rec["protocols"]:
        for m in entry["metrics"]:
            m["measured_value"] = vals[entry["test_id"]][m["metric_id"]]
    return rec


def _make_passing_d03_record(template: dict | None = None) -> dict:
    rec = copy.deepcopy(template) if template is not None else build_blank_intake_template("d03", REPO_ROOT)
    rec["run_metadata"] = {
        "operator_id": "bench_op_01",
        "date_utc": "2026-12-23T12:15:00Z",
        "serial_or_build_id": "D03-REVC-PROTO-001",
        "instrument_ids": ["SCOPE-01", "THERMO-K-02", "ANEMO-03", "SCALE-04"],
        "zero_live_dogs_confirmed": True,
    }
    vals = {
        "CTP-01": {"sto_drop_time_ms": 14.0, "dom_act_residual_v": 0.0, "ballast_mass_kg": 5.0,
                   "corner_trip_sum_kg": 4.1, "corner_trip_travel_mm": 0.8, "every_corner_both_channels": True,
                   "restart_dwell_ms": 1004.0, "rocking_ballast_rail_zero": True, "stuck_command_rail_zero": True,
                   "kcmd_single_bypass_rail_zero": True, "kcmd_edm_fault_latches_off": True, "paired_status_fault_latches_off": True},
        "CTP-02": {"max_slat_gap_mm": 3.4, "nogo_4mm_probe_blocked": True, "roller_apron_probe_blocked": True},
        "CTP-03": {"stow_interlock_drop_ms": 14.0, "damped_fold_rate_deg_s": 28.0, "unintended_drop_zero": True,
                   "rail_zero_until_reset": True},
        "CTP-04": {"thermal_cutoff_trip_c": 39.6, "splash_test_volume_ml": 510.0, "psu_bay_liquid_ingress_zero": True},
        "CTP-05": {"inward_face_velocity_mps": 0.36, "smoke_backflow_zero": True},
        "CTP-06": {"static_proof_mass_kg": 39.0, "tilt_angle_deg": 0.9, "wall_cleat_slip_zero": True},
    }
    for entry in rec["protocols"]:
        for m in entry["metrics"]:
            m["measured_value"] = vals[entry["test_id"]][m["metric_id"]]
    return rec


def _make_passing_d04_record(template: dict | None = None) -> dict:
    rec = copy.deepcopy(template) if template is not None else build_blank_intake_template("d04", REPO_ROOT)
    rec["run_metadata"] = {
        "operator_id": "bench_op_01",
        "date_utc": "2026-12-24T06:45:00Z",
        "serial_or_build_id": "D04-REVC-PROTO-001",
        "instrument_ids": ["SCOPE-01", "THERMO-K-02", "ANEMO-03", "SCALE-04", "SPL-05"],
        "zero_live_dogs_confirmed": True,
    }
    vals = {
        "CTP-01": {"sto_drop_time_ms": 14.0, "dom_act_residual_v": 0.0, "ballast_mass_kg": 5.0,
                   "corner_trip_sum_kg": 4.1, "corner_trip_travel_mm": 0.8, "every_corner_both_channels": True,
                   "restart_dwell_ms": 1004.0, "rocking_ballast_rail_zero": True, "stuck_command_rail_zero": True,
                   "kcmd_single_bypass_rail_zero": True, "kcmd_edm_fault_latches_off": True, "paired_status_fault_latches_off": True},
        "CTP-02": {"max_slat_gap_mm": 3.4, "nogo_4mm_probe_blocked": True, "roller_apron_probe_blocked": True},
        "CTP-03": {"louver_fail_open_s": 0.34, "drum_return_time_s": 0.35, "unintended_coast_zero": True,
                   "rail_zero_until_reset": True},
        "CTP-04": {"thermal_cutoff_trip_c": 39.6, "splash_test_volume_ml": 520.0, "psu_bay_liquid_ingress_zero": True},
        "CTP-05": {"inward_face_velocity_mps": 0.52, "smoke_backflow_zero": True},
        "CTP-06": {"static_proof_mass_kg": 72.0, "tilt_angle_deg": 0.7, "permanent_deformation_zero": True},
    }
    for entry in rec["protocols"]:
        for m in entry["metrics"]:
            m["measured_value"] = vals[entry["test_id"]][m["metric_id"]]
    return rec


def _make_passing_d05_record(template: dict | None = None) -> dict:
    rec = copy.deepcopy(template) if template is not None else build_blank_intake_template("d05", REPO_ROOT)
    rec["run_metadata"] = {
        "operator_id": "bench_op_01",
        "date_utc": "2026-12-23T12:30:00Z",
        "serial_or_build_id": "D05-REVB-PROTO-001",
        "instrument_ids": ["FORCE-150N-01", "THERMO-K-02", "TIMER-03"],
        "zero_live_dogs_confirmed": True,
    }
    vals = {
        "CTP-01": {"ballast_mass_kg": 5.0, "pedal_abuse_force_n": 155.0, "drum_rotation_deg": 0.2},
        "CTP-02": {"max_slat_gap_mm": 3.4, "nogo_4mm_probe_blocked": True, "exposed_nip_points_zero": True},
        "CTP-03": {"drum_return_time_s": 0.34, "epdm_flush_seal_confirmed": True},
        "CTP-04": {"splash_test_volume_ml": 510.0, "drip_tray_leakage_zero": True},
        "CTP-05": {"siphon_water_seal_mm": 35.0, "tool_free_charcoal_swap_ok": True},
        "CTP-06": {
            "static_proof_mass_kg": 67.5,
            "tilt_angle_deg": 1.1,
            "eddy_disc_peak_temp_c": 42.1,
            "spin_duration_min": 20.5,
        },
    }
    for entry in rec["protocols"]:
        for m in entry["metrics"]:
            m["measured_value"] = vals[entry["test_id"]][m["metric_id"]]
    return rec


class TestBenchIntake(unittest.TestCase):
    safety_all: dict[str, dict]
    packs_all: dict[str, dict]
    templates: dict[str, dict]

    @classmethod
    def setUpClass(cls) -> None:
        cls.safety_all = validate_all_safety_wiring(REPO_ROOT)
        cls.packs_all = validate_all_bench_packs(REPO_ROOT)
        cls.templates = {
            mid: build_blank_intake_template(mid, REPO_ROOT, safety_all=cls.safety_all, packs_all=cls.packs_all)
            for mid in BENCH_INTAKE_MACHINES
        }

    def test_tracked_blank_templates_valid_and_unmeasured(self) -> None:
        self.assertEqual(BENCH_INTAKE_MACHINES, ("d01", "d02", "d03", "d04", "d05"))
        templates = validate_tracked_intake_templates(REPO_ROOT)
        self.assertEqual(tuple(sorted(templates.keys())), BENCH_INTAKE_MACHINES)
        for mid in BENCH_INTAKE_MACHINES:
            tpl = templates[mid]
            self.assertEqual(tpl["schema"], BENCH_INTAKE_SCHEMA)
            self.assertEqual(tpl["hardware_status"], "unmeasured")
            self.assertEqual(len(tpl["protocols"]), 6)
            # Grading a blank template must report INCOMPLETE (never PASS)
            report = grade_bench_record(tpl, REPO_ROOT, canonical=self.templates[mid])
            self.assertEqual(report["overall_verdict"], "INCOMPLETE")
            self.assertFalse(report["status_boundary"]["physical_operation_authorized"])
            self.assertFalse(report["status_boundary"]["veterinary_or_animal_tested"])

    def test_passing_d01_d02_d03_and_d05_records_grade_pass_without_live_animal_clearance(self) -> None:
        for rec in (
            _make_passing_d01_record(self.templates["d01"]),
            _make_passing_d02_record(self.templates["d02"]),
            _make_passing_d03_record(self.templates["d03"]),
            _make_passing_d04_record(self.templates["d04"]),
            _make_passing_d05_record(self.templates["d05"]),
        ):
            report = grade_bench_record(rec, REPO_ROOT, canonical=self.templates[rec["machine_id"]])
            self.assertEqual(report["overall_verdict"], "PASS")
            self.assertEqual(report["passed_count"], 6)
            self.assertEqual(report["failed_count"], 0)
            self.assertEqual(report["incomplete_count"], 0)
            # Passing unmanned bench qualification MUST NEVER authorize live-dog operation
            self.assertFalse(report["status_boundary"]["physical_operation_authorized"])
            self.assertFalse(report["status_boundary"]["veterinary_or_animal_tested"])
            self.assertTrue(report["status_boundary"]["human_review_required"])

    def test_threshold_failures_grade_fail(self) -> None:
        # D01: 0.55 s rotary drum return exceeds 0.50 s spring-return ceiling -> FAIL
        bad_d01_ret = _make_passing_d01_record(self.templates["d01"])
        bad_d01_ret["protocols"][2]["metrics"][0]["measured_value"] = 0.55
        rep0 = grade_bench_record(bad_d01_ret, REPO_ROOT, canonical=self.templates["d01"])
        self.assertEqual(rep0["overall_verdict"], "FAIL")
        self.assertEqual(rep0["failed_protocols"], ["CTP-03"])

        # D04: 0.45 s LOUV1 fail-open damper exceeds 0.40 s ceiling -> FAIL
        bad_d04_louver = _make_passing_d04_record(self.templates["d04"])
        bad_d04_louver["protocols"][2]["metrics"][0]["measured_value"] = 0.45
        rep_d04 = grade_bench_record(bad_d04_louver, REPO_ROOT, canonical=self.templates["d04"])
        self.assertEqual(rep_d04["overall_verdict"], "FAIL")
        self.assertEqual(rep_d04["failed_protocols"], ["CTP-03"])

        # D02: 40.1 C thermal fuse trip exceeds 40.0 C ceiling -> FAIL
        bad_temp = _make_passing_d02_record(self.templates["d02"])
        bad_temp["protocols"][3]["metrics"][0]["measured_value"] = 40.1
        rep = grade_bench_record(bad_temp, REPO_ROOT, canonical=self.templates["d02"])
        self.assertEqual(rep["overall_verdict"], "FAIL")
        self.assertEqual(rep["failed_protocols"], ["CTP-04"])

        # D02: 26 ms STO drop exceeds 25 ms limit -> FAIL
        bad_sto = _make_passing_d02_record(self.templates["d02"])
        bad_sto["protocols"][0]["metrics"][0]["measured_value"] = 26.0
        rep2 = grade_bench_record(bad_sto, REPO_ROOT, canonical=self.templates["d02"])
        self.assertEqual(rep2["overall_verdict"], "FAIL")
        self.assertEqual(rep2["failed_protocols"], ["CTP-01"])

        # D03: 55 deg/s damped fold exceeds 45 deg/s cap -> FAIL
        bad_fold = _make_passing_d03_record(self.templates["d03"])
        bad_fold["protocols"][2]["metrics"][1]["measured_value"] = 55.0
        rep4 = grade_bench_record(bad_fold, REPO_ROOT, canonical=self.templates["d03"])
        self.assertEqual(rep4["overall_verdict"], "FAIL")
        self.assertEqual(rep4["failed_protocols"], ["CTP-03"])

        # D05: 45.5 C eddy disc exceeds 45.0 C ceiling -> FAIL
        bad_eddy = _make_passing_d05_record(self.templates["d05"])
        bad_eddy["protocols"][5]["metrics"][2]["measured_value"] = 45.5
        rep3 = grade_bench_record(bad_eddy, REPO_ROOT, canonical=self.templates["d05"])
        self.assertEqual(rep3["overall_verdict"], "FAIL")
        self.assertEqual(rep3["failed_protocols"], ["CTP-06"])

    def test_stiff_corners_and_unwanted_restarts_grade_fail(self) -> None:
        """A deck corner that opens late, and an early, stuck-command or unreset restart, fail their protocols."""
        clear_deck = ("CTP-01", (("corner_trip_sum_kg", 4.6), ("corner_trip_travel_mm", 1.1), ("every_corner_both_channels", False),
                                 ("restart_dwell_ms", 999.0), ("rocking_ballast_rail_zero", False), ("stuck_command_rail_zero", False),
                                 ("kcmd_single_bypass_rail_zero", False), ("kcmd_edm_fault_latches_off", False),
                                 ("paired_status_fault_latches_off", False)))
        after_estop = ("CTP-03", (("rail_zero_until_reset", False),))
        walk_key = ("CTP-03", (("walk_key_stopping_distance_mm", 307.3), ("walk_key_wash_rail_zero", False)))
        for mid, make_record, checks in (
            ("d01", _make_passing_d01_record, (clear_deck, after_estop)),
            ("d02", _make_passing_d02_record, (clear_deck, after_estop, walk_key)),
            ("d03", _make_passing_d03_record, (clear_deck, after_estop)),
            ("d04", _make_passing_d04_record, (clear_deck, after_estop)),
        ):
            template = self.templates[mid]
            record = make_record(template)
            metrics = {(entry["test_id"], m["metric_id"]): m for entry in record["protocols"] for m in entry["metrics"]}
            expected = {(test_id, metric_id) for test_id, bad_values in checks for metric_id, _ in bad_values}
            words = ("corner", "restart", "rail_zero", "walk_key", "paired_status", "kcmd_edm")
            self.assertEqual({key for key in metrics if any(word in key[1] for word in words)}, expected)
            for test_id, bad_values in checks:
                for metric_id, bad_value in bad_values:
                    with self.subTest(machine=record["machine_id"], metric=metric_id):
                        metric = metrics[test_id, metric_id]
                        good_value = metric["measured_value"]
                        metric["measured_value"] = bad_value
                        report = grade_bench_record(record, REPO_ROOT, canonical=template)
                        self.assertEqual(report["overall_verdict"], "FAIL")
                        self.assertEqual(report["failed_protocols"], [test_id])
                        # A log without this reading cannot pass.
                        metric["measured_value"] = None
                        report = grade_bench_record(record, REPO_ROOT, canonical=template)
                        self.assertEqual(report["overall_verdict"], "INCOMPLETE")
                        metric["measured_value"] = good_value

    def test_tamper_bool_nan_and_live_dog_flag_fail_closed(self) -> None:
        canonical = self.templates["d02"]
        base = _make_passing_d02_record(canonical)

        # zero_live_dogs_confirmed = False must raise fail-closed error
        live_dog = copy.deepcopy(base)
        live_dog["run_metadata"]["zero_live_dogs_confirmed"] = False
        with self.assertRaises(SchemaValidationError):
            grade_bench_record(live_dog, REPO_ROOT, canonical=canonical)

        # bool disguised as numeric measurement must fail closed
        bool_num = copy.deepcopy(base)
        bool_num["protocols"][0]["metrics"][0]["measured_value"] = True
        with self.assertRaises(SchemaValidationError):
            grade_bench_record(bool_num, REPO_ROOT, canonical=canonical)

        # NaN measurement must fail closed
        nan_num = copy.deepcopy(base)
        nan_num["protocols"][0]["metrics"][0]["measured_value"] = float("nan")
        with self.assertRaises(SchemaValidationError):
            grade_bench_record(nan_num, REPO_ROOT, canonical=canonical)

        # Tampering with threshold limit (e.g., loosening 40 C to 90 C) must fail closed
        tampered_limit = copy.deepcopy(base)
        tampered_limit["protocols"][3]["metrics"][0]["limit"] = 90.0
        with self.assertRaises(SchemaValidationError):
            grade_bench_record(tampered_limit, REPO_ROOT, canonical=canonical)

        # Missing instrument IDs when claiming measurements must fail closed
        no_inst = copy.deepcopy(base)
        no_inst["run_metadata"]["instrument_ids"] = []
        with self.assertRaises(SchemaValidationError):
            grade_bench_record(no_inst, REPO_ROOT, canonical=canonical)

        # Critical #3: negative physical values, tampered header/criteria, and bad metadata must fail closed
        for mutate in (
            lambda d: d["protocols"][0]["metrics"][0].__setitem__("measured_value", -5.0),
            lambda d: d["protocols"][1]["metrics"][0].__setitem__("measured_value", -1.0),
            lambda d: d["protocols"][5]["metrics"][1].__setitem__("measured_value", -2.0),
            lambda d: d.__setitem__("cad_revision", "rev_a"),
            lambda d: d.__setitem__("hardware_status", "banana"),
            lambda d: d.__setitem__("schema_version", 99),
            lambda d: d["protocols"][0].__setitem__("target_criteria", "loosened"),
            lambda d: d["run_metadata"].__setitem__("operator_id", None),
            lambda d: d["run_metadata"].__setitem__("operator_id", 123),
            lambda d: d["run_metadata"].__setitem__("date_utc", "not-a-date"),
            lambda d: d["run_metadata"].__setitem__("serial_or_build_id", ""),
        ):
            bad = copy.deepcopy(base)
            mutate(bad)
            with self.assertRaises(SchemaValidationError):
                grade_bench_record(bad, REPO_ROOT, canonical=canonical)

    def test_cli_grade_returns_distinct_exit_codes_for_pass_fail_incomplete(self) -> None:
        import io
        import json
        import tempfile
        from contextlib import redirect_stdout

        from dog_machines.bench_intake import main as intake_main

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            pass_p = tdir / "pass.json"
            pass_p.write_text(json.dumps(_make_passing_d02_record(self.templates["d02"])), encoding="utf-8")
            fail_rec = _make_passing_d02_record(self.templates["d02"])
            fail_rec["protocols"][3]["metrics"][0]["measured_value"] = 41.0
            fail_p = tdir / "fail.json"
            fail_p.write_text(json.dumps(fail_rec), encoding="utf-8")
            inc_p = REPO_ROOT / "bench_logs" / "d02_ctp_template.json"

            buf = io.StringIO()
            with redirect_stdout(buf):
                self.assertEqual(intake_main(["--grade", str(pass_p)]), 0)
                self.assertEqual(intake_main(["--grade", str(fail_p)]), 2)
                self.assertEqual(intake_main(["--grade", str(inc_p)]), 3)


if __name__ == "__main__":
    unittest.main()
