"""Regression tests for the D02 timing sweep and replay CLI."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from dog_machines.d02_hil_sweep import CASES, FaultCase, Pulse, _run_case, main
from dog_machines.hil_sweep import FOREVER_MS
from dog_machines.ledger import (
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
)
from dog_machines.safety_hil import D02PlantSim, _load_hil_thresholds
from dog_machines.schemas import SchemaValidationError, validate_status_boundary


class TestD02HilSweep(unittest.TestCase):
    def run_cli(self, *args: str) -> tuple[int, dict]:
        output = io.StringIO()
        with redirect_stdout(output):
            status = main(list(args))
        return status, json.loads(output.getvalue())

    def test_sweep_passes_all_distinct_cases(self) -> None:
        status, report = self.run_cli("--sweep")
        self.assertEqual(status, 0)
        self.assertEqual(len(set(CASES)), 3150)
        self.assertEqual(report["cases_tested"], 3150)
        self.assertEqual(report["cases_failed"], 0)
        # Wave 21 published IDs 1-2610, so they must keep their numbers.
        self.assertEqual(
            report["case_groups"]["overlap"], {"first_case_id": 1, "cases_tested": 2610, "cases_failed": 0}
        )
        self.assertEqual(
            report["case_groups"]["kcmd_weld"], {"first_case_id": 3123, "cases_tested": 28, "cases_failed": 0}
        )
        self.assertIsNone(report["first_failed_case"])
        validate_status_boundary(report["status_boundary"], "d02_hil_sweep.--sweep")
        validate_no_currency(report, "d02_hil_sweep.--sweep")
        validate_no_host_paths(report, "d02_hil_sweep.--sweep")
        self.assertEqual(report["hardware_status"], "unmeasured")
        self.assertEqual(report["bench_measurements"], [])

    def test_replay_shows_masked_mismatch_then_latch_through_mains_recovery(self) -> None:
        case_id = CASES.index(FaultCase(True, 1, Pulse(20, 2), Pulse(21, 6))) + 1
        self.assertEqual(case_id, 1899)
        status, report = self.run_cli("--replay", str(case_id))
        self.assertEqual(status, 0)
        validate_status_boundary(report["status_boundary"], "d02_hil_sweep.--replay")
        validate_no_currency(report, "d02_hil_sweep.--replay")
        validate_no_host_paths(report, "d02_hil_sweep.--replay")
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
            self.assertFalse(ticks[tick_ms]["ksafe1_closed"])
            self.assertTrue(ticks[tick_ms]["cross_fault"])
            self.assertEqual(ticks[tick_ms]["dom_act_v"], 0)
            self.assertEqual(ticks[tick_ms]["wash_w"], 0)
            self.assertEqual(ticks[tick_ms]["scraper_w"], 0)
        # SPR_BRK loses its supply at 22 ms, when the mains dip takes the bus below 18 V. The belt keeps its speed until
        # the brake grips 31 ms later, then slows on every tick.
        self.assertEqual([ticks[tick_ms]["belt_mps"] for tick_ms in range(1, 53)], [0.45] * 52)
        self.assertTrue(all(ticks[tick_ms]["belt_mps"] < ticks[tick_ms - 1]["belt_mps"] for tick_ms in range(53, 91)))
        self.assertEqual(self.run_cli("--replay", str(case_id)), (status, report))

    def test_sweep_reports_a_replayable_first_failure(self) -> None:
        original_step = D02PlantSim.step_1ms

        def stuck_relay(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            plant.ksafe1.closed = True
            plant.dom_act_voltage_v = plant.belt_voltage_v = 24.0
            sample.update(ksafe1_closed=True, dom_act_v=24.0)
            return sample

        with patch.object(D02PlantSim, "step_1ms", stuck_relay):
            status, report = self.run_cli("--sweep")
            self.assertEqual(status, 2)
            self.assertEqual(report["cases_failed"], len(CASES))
            failure = report["first_failed_case"]
            self.assertEqual(failure["case_id"], 1)
            violation = failure["first_violation"]
            self.assertEqual(violation["check"], "actuator_rail_isolation")
            expected_tick = report["occupancy_start_ms"] + report["sto_drop_limit_ms"] - 1
            self.assertEqual(violation["sample"]["t_ms"], expected_tick)
            status, replay = self.run_cli("--replay", str(failure["case_id"]))
            self.assertEqual(status, 2)
            self.assertEqual(replay["case"]["first_violation"], violation)

    def test_replay_detects_residual_and_negative_voltage_on_first_open_tick(self) -> None:
        original_step = D02PlantSim.step_1ms

        for bad_voltage in (1.0, -0.5):
            with self.subTest(bad_voltage=bad_voltage):
                def leaking_relay(
                    plant: D02PlantSim,
                    bad_v: float = bad_voltage,
                ) -> dict[str, float | bool | int]:
                    was_closed = plant.ksafe1.closed
                    sample = original_step(plant)
                    if was_closed and not plant.ksafe1.closed:
                        plant.dom_act_voltage_v = bad_v
                        sample["dom_act_v"] = bad_v
                    return sample

                with patch.object(D02PlantSim, "step_1ms", leaking_relay):
                    status, report = self.run_cli("--replay", "1")
                self.assertEqual(status, 2)
                violation = report["case"]["first_violation"]
                self.assertEqual(violation["check"], "actuator_rail_isolation")
                self.assertEqual(violation["sample"]["dom_act_v"], bad_voltage)
                self.assertEqual(violation["sample"]["t_ms"], 33)

    def test_replay_detects_unbraked_belt_and_actuator_power_while_isolated(self) -> None:
        original_step = D02PlantSim.step_1ms

        def unbraked_belt(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if not plant.ksafe1.closed:
                plant.belt_speed_mps = 0.45
                sample["belt_mps"] = 0.45
            return sample

        def restarted_belt(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if plant.t_ms == 150:
                plant.belt_speed_mps = 0.002
                sample["belt_mps"] = 0.002
            return sample

        def leaking_wash(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if not plant.ksafe1.closed:
                plant.wash_power_w = 152.0
            return sample

        def leaking_scraper(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if not plant.ksafe1.closed:
                plant.scraper_power_w = 52.0
            return sample

        scenarios = [
            # SPR_BRK grips 31 ms after KSAFE1 opens at 33 ms, and the belt has stopped by 110 ms.
            ("unbraked_belt", "1", unbraked_belt, 64),
            ("restarted_belt", "2987", restarted_belt, 150),
            ("leaking_wash", "1", leaking_wash, 33),
            ("leaking_scraper", "1", leaking_scraper, 33),
        ]
        for label, case_id, hook, expected_tick in scenarios:
            with self.subTest(label=label), patch.object(D02PlantSim, "step_1ms", hook):
                status, report = self.run_cli("--replay", case_id)
                self.assertEqual(status, 2)
                violation = report["case"]["first_violation"]
                self.assertEqual(violation["check"], "actuator_output_while_isolated")
                self.assertEqual(violation["sample"]["t_ms"], expected_tick)

    def test_replay_detects_cross_fault_latch_drop_and_spurious_latch(self) -> None:
        original_step = D02PlantSim.step_1ms

        def cleared_latch(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if plant.t_ms == 60:
                plant.ksafe1.cross_fault_latched = False
                sample["cross_fault"] = False
            return sample

        def premature_latch(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if plant.t_ms == 20:
                plant.ksafe1.cross_fault_latched = True
                sample["cross_fault"] = True
            return sample

        for label, hook, expected_tick in (
            ("cleared_latch", cleared_latch, 60),
            ("premature_latch", premature_latch, 20),
        ):
            with self.subTest(label=label), patch.object(D02PlantSim, "step_1ms", hook):
                status, report = self.run_cli("--replay", "1899")
                self.assertEqual(status, 2)
                violation = report["case"]["first_violation"]
                self.assertEqual(violation["check"], "cross_fault_latch")
                self.assertEqual(violation["sample"]["t_ms"], expected_tick)

    def test_replay_detects_recovery_failure_mains_drop_and_brownout_reclose(self) -> None:
        original_step = D02PlantSim.step_1ms

        def stuck_open_on_recovery(plant: D02PlantSim) -> dict[str, float | bool | int]:
            prev_speed = plant.belt_speed_mps
            sample = original_step(plant)
            if plant.t_ms >= 60:
                plant.ksafe1.closed = False
                plant.dom_act_voltage_v = plant.belt_voltage_v = 0.0
                plant.wash_power_w = 0.0
                plant.scraper_power_w = 0.0
                plant.belt_speed_mps = max(0.0, prev_speed - plant._brake_decel_mps2 * 0.001)
                sample.update(
                    ksafe1_closed=False,
                    dom_act_v=0.0,
                    belt_mps=round(plant.belt_speed_mps, 3),
                )
            return sample

        # The dog leaves at 60 ms and KSAFE1 must re-close after 1000 clear ticks, at 1059 ms.
        # The commands go off at 40 ms, because a live command keeps it open.
        recovery_case_id = CASES.index(FaultCase(False, duration_ms=1070, idle=Pulse(40, FOREVER_MS))) + 1
        self.assertEqual(recovery_case_id, 2987)
        with patch.object(D02PlantSim, "step_1ms", stuck_open_on_recovery):
            status, report = self.run_cli("--replay", str(recovery_case_id))
        self.assertEqual(status, 2)
        self.assertEqual(report["case"]["first_violation"]["check"], "relay_recovery_on_healthy_inputs")
        self.assertEqual(report["case"]["first_violation"]["sample"]["t_ms"], 1059)

        mains_case_id = CASES.index(FaultCase(False, None, None, Pulse(6, 6))) + 1

        def ignored_mains_loss(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if plant.t_ms <= 11:
                plant.kest1.closed = plant.ksafe1.closed = True
                plant.dom_act_voltage_v = plant.belt_voltage_v = 24.0
                sample.update(ksafe1_closed=True, dom_act_v=24.0)
            return sample

        with patch.object(D02PlantSim, "step_1ms", ignored_mains_loss):
            status, report = self.run_cli("--replay", str(mains_case_id))
        self.assertEqual(status, 2)
        self.assertEqual(report["case"]["first_violation"]["check"], "actuator_rail_isolation")
        self.assertEqual(report["case"]["first_violation"]["sample"]["t_ms"], 11)

        def brownout_reclose(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if plant.t_ms == 10:
                plant.kest1.closed = plant.ksafe1.closed = True
                plant.dom_act_voltage_v = plant.belt_voltage_v = plant.psu_voltage_v
                sample.update(ksafe1_closed=True, dom_act_v=round(plant.psu_voltage_v, 2))
            return sample

        with patch.object(D02PlantSim, "step_1ms", brownout_reclose):
            status, report = self.run_cli("--replay", str(mains_case_id))
        self.assertEqual(status, 2)
        self.assertEqual(report["case"]["first_violation"]["check"], "actuator_rail_isolation")
        self.assertEqual(report["case"]["first_violation"]["sample"]["t_ms"], 10)

        handoff_case_id = CASES.index(FaultCase(False, None, Pulse(6, 14), None)) + 1

        def handoff_reclose(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if plant.t_ms == 20:
                plant.ksafe1.closed = True
                plant.dom_act_voltage_v = plant.belt_voltage_v = 24.0
                sample.update(ksafe1_closed=True, dom_act_v=24.0)
            return sample

        with patch.object(D02PlantSim, "step_1ms", handoff_reclose):
            status, report = self.run_cli("--replay", str(handoff_case_id))
        self.assertEqual(status, 2)
        self.assertEqual(report["case"]["first_violation"]["check"], "actuator_rail_isolation")
        self.assertEqual(report["case"]["first_violation"]["sample"]["t_ms"], 20)

    def test_invalid_case_id_cli_args_and_thresholds_fail_closed(self) -> None:
        bad_cli_args = [
            [],
            ["--sweep", "--replay", "1"],
            ["--replay", "abc"],
            ["--replay", "-1"],
            ["--replay", "0"],
            ["--replay", str(len(CASES) + 1)],
        ]
        for argv in bad_cli_args:
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(argv)
            self.assertEqual(exc.exception.code, 2)

        thresholds = _load_hil_thresholds(repo_root_from_module())
        for bad_id in (-1, 0, len(CASES) + 1, True, False):
            with self.subTest(bad_id=bad_id), self.assertRaises(ValueError):
                _run_case(bad_id, thresholds)

        bad_thresholds = [
            {**thresholds, "d02_sto_drop_limit_ms": float("nan")},
            {**thresholds, "d02_sto_drop_limit_ms": True},
            {**thresholds, "d02_sto_drop_limit_ms": 0.0},
            {**thresholds, "d02_sto_drop_limit_ms": 41.0},
            {**thresholds, "d02_dom_act_residual_max_v": -0.1},
            {**thresholds, "d02_thermal_cutoff_c": 0.0},
        ]
        for bad in bad_thresholds:
            with self.subTest(bad=bad), self.assertRaises(SchemaValidationError):
                _run_case(1, bad)

        original_step = D02PlantSim.step_1ms

        def nan_voltage(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if not plant.ksafe1.closed:
                plant.dom_act_voltage_v = float("nan")
            return sample

        with patch.object(D02PlantSim, "step_1ms", nan_voltage):
            result = _run_case(1, thresholds)
        self.assertEqual(result["first_violation"]["check"], "actuator_rail_isolation")

        def nan_belt(plant: D02PlantSim) -> dict[str, float | bool | int]:
            sample = original_step(plant)
            if not plant.ksafe1.closed:
                plant.belt_speed_mps = float("nan")
            return sample

        with patch.object(D02PlantSim, "step_1ms", nan_belt):
            result = _run_case(1, thresholds)
        self.assertEqual(result["first_violation"]["check"], "actuator_output_while_isolated")
