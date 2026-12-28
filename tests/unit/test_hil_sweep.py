"""Tests for the shared KSAFE1 relay model and the D01-D04 timing sweep."""

from __future__ import annotations

import io
import json
import math
import unittest
from contextlib import redirect_stderr, redirect_stdout
from typing import Any
from unittest.mock import patch

from dog_machines import d02_hil_sweep, safety_hil
from dog_machines.hil_sweep import (
    CASE_GROUPS,
    CASES,
    MACHINES,
    FaultCase,
    Pulse,
    main,
    run_case,
)
from dog_machines.ledger import (
    repo_root_from_module,
    validate_no_currency,
    validate_no_host_paths,
)
from dog_machines.safety_hil import RELAY_DROP_MS, Ksafe1Plant, _load_hil_thresholds
from dog_machines.safety_wiring import RESTART_DWELL_MS
from dog_machines.schemas import SchemaValidationError, validate_status_boundary

THRESHOLDS = _load_hil_thresholds(repo_root_from_module())
RELAY_STEP = Ksafe1Plant._step_ksafe1


def case_id(case: FaultCase) -> int:
    return CASES.index(case) + 1


def first_violation(machine_id: str, case: FaultCase) -> tuple[str, int] | None:
    violation = run_case(machine_id, case_id(case), THRESHOLDS)["first_violation"]
    return violation and (violation["check"], violation["sample"]["t_ms"])


def relay(step: Any) -> Any:
    """Swap the relay under test on every machine."""
    return patch.object(Ksafe1Plant, "_step_ksafe1", step)


def wave21_relay(
    plant: Ksafe1Plant, *, occupied: bool, interlock_open: bool, supply_ok: bool, supply_lost: bool
) -> None:
    """The relay before Wave 22: one healthy tick cancels a drop and re-closes it."""
    ch1_closed = not interlock_open and (plant.occ1_ch1_welded_closed or not occupied)
    ch2_closed = not interlock_open and not occupied
    plant._cross_mismatch_ms = plant._cross_mismatch_ms + 1 if ch1_closed != ch2_closed else 0
    if plant._cross_mismatch_ms >= 2:
        plant.ksafe1_cross_fault_latched = True
    if supply_ok and ch1_closed and ch2_closed and not plant.ksafe1_cross_fault_latched:
        plant._sto_open_ms = 0
        plant.ksafe1_closed = True
    else:
        plant._sto_open_ms += 1
        if plant._sto_open_ms >= 14 or supply_lost:
            plant.ksafe1_closed = False


class TestKsafe1Relay(unittest.TestCase):
    def visit(self, machine_id: str, *, ticks: int, occupied: Any, **state: Any) -> tuple[Ksafe1Plant, dict[int, bool]]:
        """Run one plant with its commands held on. Return it with the relay state at each tick."""
        machine = MACHINES[machine_id]
        plant = machine.plant(**machine.energized, **state)
        closed = {}
        for tick in range(1, ticks + 1):
            plant.dog_mass_kg = 5.0 if occupied(tick) else 0.0
            plant.step_1ms()
            closed[tick] = plant.ksafe1_closed
        return plant, closed

    def test_relay_drops_on_time_and_recloses_after_the_dwell(self) -> None:
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                _, closed = self.visit(machine_id, ticks=1100, occupied=lambda t: 20 <= t < 60)
                edges = [t for t in range(2, 1101) if closed[t] != closed[t - 1]]
                self.assertEqual(edges, [19 + RELAY_DROP_MS, 59 + RESTART_DWELL_MS])
                self.assertEqual(edges, [33, 1059])

    def test_chattering_pad_never_reenergizes_the_rail(self) -> None:
        # One clear tick in every 15 kept the Wave 21 relay closed under the dog.
        def chatter(tick: int) -> bool:
            return tick >= 20 and (tick - 20) % 15 != 1

        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                _, closed = self.visit(machine_id, ticks=3000, occupied=chatter)
                self.assertFalse(any(closed[t] for t in range(33, 3001)))
                with relay(wave21_relay):
                    _, closed = self.visit(machine_id, ticks=3000, occupied=chatter)
                self.assertTrue(any(closed[t] for t in range(45, 3001)))

    def test_welded_contact_latches_until_power_off_on_every_machine(self) -> None:
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id):
                plant, closed = self.visit(
                    machine_id, ticks=60 + 3 * RESTART_DWELL_MS, occupied=lambda t: 20 <= t < 60,
                    occ1_ch1_welded_closed=True,
                )
                self.assertTrue(plant.ksafe1_cross_fault_latched)
                self.assertFalse(any(closed[t] for t in range(33, len(closed) + 1)))
                self.assertEqual(plant.dom_act_voltage_v, 0.0)

    def test_dwell_covers_twice_the_assumed_hop(self) -> None:
        airborne_ms = 2000 * math.sqrt(2 * 0.30 / 9.81)
        self.assertGreaterEqual(RESTART_DWELL_MS, 2 * airborne_ms)
        for machine_id in MACHINES:
            self.assertEqual(THRESHOLDS[f"{machine_id}_restart_dwell_ms"], RESTART_DWELL_MS)


class TestHilSweep(unittest.TestCase):
    def run_cli(self, *args: str, entry: Any = main) -> tuple[int, dict[str, Any]]:
        output = io.StringIO()
        with redirect_stdout(output):
            status = entry(list(args))
        return status, json.loads(output.getvalue())

    def test_every_case_passes_on_every_machine(self) -> None:
        status, report = self.run_cli("--sweep")
        self.assertEqual(status, 0)
        self.assertEqual([m["machine_id"] for m in report["machines"]], ["d01", "d02", "d03", "d04"])
        self.assertEqual((report["cases_tested"], report["cases_failed"]), (4 * 2986, 0))
        for machine in report["machines"]:
            self.assertEqual((machine["cases_tested"], machine["cases_failed"]), (2986, 0))
            self.assertIsNone(machine["first_failed_case"])
            self.assertEqual(
                {name: (g["first_case_id"], g["cases_tested"]) for name, g in machine["case_groups"].items()},
                {"overlap": (1, 2610), "late_bounce": (2611, 220), "chatter": (2831, 120), "recovery": (2951, 36)},
            )
        self.assertEqual(report["hardware_status"], "unmeasured")
        self.assertEqual(report["bench_measurements"], [])
        validate_status_boundary(report["status_boundary"], "hil_sweep.--sweep")
        validate_no_currency(report, "hil_sweep.--sweep")
        validate_no_host_paths(report, "hil_sweep.--sweep")

    def test_case_ids_are_distinct_and_stable(self) -> None:
        self.assertEqual(len(set(CASES)), len(CASES))
        for number, expected in (
            (1, FaultCase(False)),
            (1899, FaultCase(True, 1, Pulse(20, 2), Pulse(21, 6))),
            (2610, FaultCase(True, 2, Pulse(34, 25), Pulse(34, 6))),
            (2611, FaultCase(False, 3)),
            (2831, FaultCase(False, 1, bounce_every_ms=2)),
            (2951, FaultCase(False, duration_ms=1070)),
        ):
            self.assertEqual(CASES[number - 1], expected)

    def test_verification_guide_lists_the_current_case_ids(self) -> None:
        guide = (repo_root_from_module() / "docs" / "SAFETY_HIL_VERIFICATION.md").read_text(encoding="utf-8")
        first_id = 1
        for name, group in CASE_GROUPS.items():
            self.assertIn(f"| `{name}` | `{first_id}`–`{first_id + len(group) - 1}` |", guide)
            first_id += len(group)
        self.assertIn(f"runs `{len(CASES):,}` cases on each machine", guide)

    def test_wave21_relay_fails_on_every_machine(self) -> None:
        # Bounces inside the drop delay postponed it. Later ones re-energized the rail under the dog.
        for machine_id in MACHINES:
            with self.subTest(machine=machine_id), relay(wave21_relay):
                for case, tick in ((FaultCase(False, 13), 44), (FaultCase(False, 14), 34), (FaultCase(False), 60)):
                    self.assertEqual(first_violation(machine_id, case), ("actuator_rail_isolation", tick))

    def test_sweep_catches_each_way_to_break_the_relay(self) -> None:
        def with_dwell(dwell_ms: int) -> Any:
            def step(plant: Ksafe1Plant, **inputs: bool) -> None:
                plant.restart_dwell_ms = dwell_ms
                RELAY_STEP(plant, **inputs)
            return step

        def dwell_keeps_counting(plant: Ksafe1Plant, **inputs: bool) -> None:
            healthy_ms = plant._sto_healthy_ms
            RELAY_STEP(plant, **inputs)
            if not plant.ksafe1_closed:
                plant._sto_healthy_ms = max(plant._sto_healthy_ms, healthy_ms)

        def bounce_cancels_drop(plant: Ksafe1Plant, **inputs: bool) -> None:
            RELAY_STEP(plant, **inputs)
            if plant.ksafe1_closed and plant._sto_healthy_ms:
                plant._sto_open_ms = 0

        def weld_not_latched(plant: Ksafe1Plant, **inputs: bool) -> None:
            RELAY_STEP(plant, **inputs)
            plant.ksafe1_cross_fault_latched = False

        def with_drop(drop_ms: int) -> Any:
            def step(plant: Ksafe1Plant, **inputs: bool) -> None:
                with patch.object(safety_hil, "RELAY_DROP_MS", drop_ms):
                    RELAY_STEP(plant, **inputs)
            return step

        isolation, recovery = "actuator_rail_isolation", "relay_recovery_on_healthy_inputs"
        plain = FaultCase(False)
        full_recovery = FaultCase(False, duration_ms=1070)
        reentry = FaultCase(False, reentry=Pulse(560, 25), duration_ms=1595)
        for label, step, case, expected in (
            ("dwell 1 ms short", with_dwell(999), full_recovery, (isolation, 1058)),
            ("dwell 1 ms long", with_dwell(1001), full_recovery, (recovery, 1059)),
            ("dwell survives a second visit", dwell_keeps_counting, reentry, (isolation, 1084)),
            ("bounce cancels the drop", bounce_cancels_drop, FaultCase(False, 12), (isolation, 44)),
            ("weld is not latched", weld_not_latched, FaultCase(True), ("cross_fault_latch", 21)),
            ("drop at the 25 ms limit", with_drop(25), plain, None),
            ("drop 1 ms late", with_drop(26), plain, (isolation, 44)),
        ):
            for machine_id in MACHINES:
                with self.subTest(label=label, machine=machine_id):
                    self.assertIsNone(first_violation(machine_id, case))
                    with relay(step):
                        self.assertEqual(first_violation(machine_id, case), expected)

    def test_sweep_catches_a_load_or_motion_left_running(self) -> None:
        for machine_id, machine in MACHINES.items():
            step_1ms = machine.plant.step_1ms
            for attr in filter(None, (*machine.loads.values(), machine.motion)):
                def left_running(plant: Any, attr: str = attr, step_1ms: Any = step_1ms) -> dict[str, Any]:
                    before = getattr(plant, attr)
                    sample = step_1ms(plant)
                    if not plant.ksafe1_closed:
                        setattr(plant, attr, before or 50.0)
                    return sample

                with self.subTest(machine=machine_id, attr=attr), patch.object(machine.plant, "step_1ms", left_running):
                    self.assertEqual(
                        first_violation(machine_id, FaultCase(False)), ("actuator_output_while_isolated", 33)
                    )

    def test_replay_names_each_machines_inputs_and_loads(self) -> None:
        number = str(case_id(FaultCase(False, None, Pulse(34, 25))))
        for machine_id, columns in {
            "d01": {"paw1_tripped", "gate_w", "wash_w"},
            "d02": {"paw1_tripped", "wash_w", "scraper_w"},
            "d03": {"deck_unlatched", "gate_w", "mist_w"},
            "d04": {"port1_tripped", "gate_w", "wash_w"},
        }.items():
            with self.subTest(machine=machine_id):
                status, report = self.run_cli("--replay", number, "--machine", machine_id)
                self.assertEqual((status, report["machine_id"]), (0, machine_id))
                self.assertIsNone(report["case"]["first_violation"])
                trace = report["case"]["trace_samples"]
                self.assertEqual([sample["t_ms"] for sample in trace], list(range(1, 91)))
                self.assertLessEqual(columns, trace[0].keys())

        # The Wave 21 command prints the same D02 replay.
        self.assertEqual(
            self.run_cli("--replay", number, entry=d02_hil_sweep.main),
            self.run_cli("--replay", number, "--machine", "d02"),
        )

    def test_invalid_arguments_and_limits_fail_closed(self) -> None:
        for entry, argv in (
            (main, []),
            (main, ["--replay", "1"]),
            (main, ["--replay", "1", "--machine", "all"]),
            (main, ["--replay", str(len(CASES) + 1), "--machine", "d01"]),
            (main, ["--sweep", "--machine", "d05"]),
            (d02_hil_sweep.main, ["--sweep", "--machine", "d01"]),
        ):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                entry(argv)
            self.assertEqual(exc.exception.code, 2)

        with self.assertRaises(ValueError):
            run_case("d05", 1, THRESHOLDS)
        # The recovery cases stop 10 ms after the assumed dwell, so a longer limit needs longer cases.
        for bad_dwell in (0.0, 25.0, RESTART_DWELL_MS + 1.0, float("nan"), True):
            for machine_id in MACHINES:
                limits = {**THRESHOLDS, f"{machine_id}_restart_dwell_ms": bad_dwell}
                with self.subTest(machine=machine_id, dwell=bad_dwell), self.assertRaises(SchemaValidationError):
                    run_case(machine_id, 1, limits)


if __name__ == "__main__":
    unittest.main()
