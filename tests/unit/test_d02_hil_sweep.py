"""Regression tests for the D02 timing sweep and replay CLI."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from dog_machines.d02_hil_sweep import CASES, FaultCase, Pulse, main
from dog_machines.safety_hil import D02PlantSim


class TestD02HilSweep(unittest.TestCase):
    def run_cli(self, *args: str) -> tuple[int, dict]:
        output = io.StringIO()
        with redirect_stdout(output):
            status = main(list(args))
        return status, json.loads(output.getvalue())

    def test_sweep_passes_all_distinct_cases(self) -> None:
        status, report = self.run_cli("--sweep")
        self.assertEqual(status, 0)
        self.assertEqual(len(set(CASES)), 2610)
        self.assertEqual(report["cases_tested"], 2610)
        self.assertEqual(report["cases_failed"], 0)
        self.assertIsNone(report["first_failed_case"])
        self.assertTrue(report["status_boundary"]["simulation_only"])
        self.assertFalse(report["status_boundary"]["physical_operation_authorized"])
        self.assertEqual(report["hardware_status"], "unmeasured")
        self.assertEqual(report["bench_measurements"], [])

    def test_replay_shows_masked_mismatch_then_latch_through_mains_recovery(self) -> None:
        case_id = CASES.index(FaultCase(True, 1, Pulse(20, 2), Pulse(21, 6))) + 1
        status, report = self.run_cli("--replay", str(case_id))
        self.assertEqual(status, 0)
        case = report["case"]
        self.assertEqual(case["case_id"], case_id)
        ticks = {sample["t_ms"]: sample for sample in case["trace_samples"]}
        self.assertEqual(list(ticks), list(range(1, 91)))
        self.assertTrue(ticks[20]["paw1_tripped"])
        self.assertFalse(ticks[21]["occupied"])
        self.assertFalse(ticks[22]["cross_fault"])
        self.assertTrue(ticks[23]["cross_fault"])
        self.assertTrue(ticks[26]["mains_lost"])
        self.assertFalse(ticks[27]["mains_lost"])
        self.assertGreater(ticks[27]["psu_v"], 0)
        self.assertFalse(ticks[60]["occupied"])
        for tick_ms in range(27, 91):
            self.assertEqual(ticks[tick_ms]["dom_act_v"], 0)
            self.assertEqual(ticks[tick_ms]["wash_w"], 0)
            self.assertEqual(ticks[tick_ms]["scraper_w"], 0)
        self.assertEqual(self.run_cli("--replay", str(case_id)), (status, report))

    def test_sweep_reports_a_replayable_first_failure(self) -> None:
        original_step = D02PlantSim.step_1ms

        def stuck_relay(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            plant.ksafe1_closed = True
            plant.dom_act_voltage_v = 24.0
            sample.update(ksafe1_closed=True, dom_act_v=24.0)
            return sample

        with patch.object(D02PlantSim, "step_1ms", stuck_relay):
            status, report = self.run_cli("--sweep")
            self.assertEqual(status, 2)
            failure = report["first_failed_case"]
            violation = failure["first_violation"]
            self.assertEqual(violation["check"], "actuator_rail_isolation")
            expected_tick = report["occupancy_start_ms"] + report["sto_drop_limit_ms"] - 1
            self.assertEqual(violation["sample"]["t_ms"], expected_tick)
            status, replay = self.run_cli("--replay", str(failure["case_id"]))
            self.assertEqual(status, 2)
            self.assertEqual(replay["case"]["first_violation"], violation)

    def test_replay_detects_residual_voltage_on_first_open_tick(self) -> None:
        original_step = D02PlantSim.step_1ms

        def leaking_relay(plant: D02PlantSim) -> dict[str, float | bool | int]:
            was_closed = plant.ksafe1_closed
            sample = original_step(plant)
            if was_closed and not plant.ksafe1_closed:
                plant.dom_act_voltage_v = 1.0
                sample["dom_act_v"] = 1.0
            return sample

        with patch.object(D02PlantSim, "step_1ms", leaking_relay):
            status, report = self.run_cli("--replay", "1")
        self.assertEqual(status, 2)
        violation = report["case"]["first_violation"]
        self.assertEqual(violation["check"], "actuator_rail_isolation")
        self.assertEqual(violation["sample"]["dom_act_v"], 1.0)
        self.assertEqual(violation["sample"]["t_ms"], 33)

    def test_invalid_case_id_is_rejected(self) -> None:
        for case_id in (0, len(CASES) + 1):
            with self.subTest(case_id=case_id), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(["--replay", str(case_id)])
            self.assertEqual(exc.exception.code, 2)
