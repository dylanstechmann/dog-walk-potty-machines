"""Explore timing overlaps in the D02 relay model and replay individual cases."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from itertools import product
from typing import Any

from dog_machines.ledger import repo_root_from_module
from dog_machines.safety_hil import D02PlantSim, _load_hil_thresholds
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
)


SCHEMA = "dog-walk-potty-machines/d02-hil-sweep/1"
OCCUPANCY_START_MS = 20
OCCUPANCY_END_MS = 60
DURATION_MS = 90
PULSE_OFFSETS_MS = (-14, -2, 0, 1, 2, 13, 14)
CROSS_FAULT_DELAY_MS = 2
# On AC loss, PSU1 decays linearly from 24 V to 0 V over 6 ms; tick 2 (16 V) is below the 18 V STO threshold.
PSU_BROWNOUT_MS = 2
PSU_DECAY_MS = 6


@dataclass(frozen=True)
class Pulse:
    start_ms: int
    duration_ms: int

    def active_at(self, tick_ms: int) -> bool:
        return self.start_ms <= tick_ms < self.start_ms + self.duration_ms


@dataclass(frozen=True)
class FaultCase:
    occ1_ch1_welded_closed: bool
    bounce_after_ms: int | None
    paw1_trip: Pulse | None
    mains_loss: Pulse | None


def _pulses(*durations_ms: int) -> tuple[Pulse | None, ...]:
    return (None,) + tuple(
        Pulse(OCCUPANCY_START_MS + offset, duration)
        for offset, duration in product(PULSE_OFFSETS_MS, durations_ms)
    )


# The order defines the one-based case IDs for this schema version.
CASES = tuple(
    FaultCase(*inputs)
    for inputs in product((False, True), (None, 1, 2), _pulses(1, 2, 14, 25), _pulses(1, PSU_DECAY_MS))
)


def _validated_d02_thresholds(thresholds: dict[str, Any]) -> tuple[float, int, float, float]:
    relay_deadline_ms = require_finite_num(thresholds["d02_sto_drop_limit_ms"], "d02_sto_drop_limit_ms")
    relay_deadline_ticks = math.floor(relay_deadline_ms)
    max_window_ms = OCCUPANCY_END_MS - OCCUPANCY_START_MS
    if not 1 <= relay_deadline_ticks <= max_window_ms:
        raise SchemaValidationError(
            f"d02_sto_drop_limit_ms must fall within [1, {max_window_ms}] ms, got {relay_deadline_ms!r}"
        )
    residual_limit_v = require_finite_num(
        thresholds["d02_dom_act_residual_max_v"], "d02_dom_act_residual_max_v"
    )
    if residual_limit_v < 0.0:
        raise SchemaValidationError(
            f"d02_dom_act_residual_max_v must be >= 0 V, got {residual_limit_v!r}"
        )
    thermal_cutoff_c = require_finite_num(thresholds["d02_thermal_cutoff_c"], "d02_thermal_cutoff_c")
    if thermal_cutoff_c <= 0.0:
        raise SchemaValidationError(
            f"d02_thermal_cutoff_c must be > 0 C, got {thermal_cutoff_c!r}"
        )
    return relay_deadline_ms, relay_deadline_ticks, residual_limit_v, thermal_cutoff_c


def _run_case(case_id: int, thresholds: dict[str, Any], *, replay: bool = False) -> dict[str, Any]:
    if isinstance(case_id, bool) or not isinstance(case_id, int) or not 1 <= case_id <= len(CASES):
        raise ValueError(f"case_id must be an integer between 1 and {len(CASES)}, got {case_id!r}")
    _, relay_deadline_ticks, residual_limit_v, thermal_cutoff_c = _validated_d02_thresholds(thresholds)
    case = CASES[case_id - 1]
    plant = D02PlantSim(
        occ1_ch1_welded_closed=case.occ1_ch1_welded_closed,
        mcu_force_wash_cmd=True,
        mcu_force_belt_cmd=True,
        belt_speed_mps=0.45,
        tfuse_trip_c=thermal_cutoff_c - 0.4,
    )
    bounce_ms = None if case.bounce_after_ms is None else OCCUPANCY_START_MS + case.bounce_after_ms
    mismatch_ticks = interlock_ticks = mains_loss_ticks = 0
    expect_cross_fault = False
    first_violation = None
    trace = []

    for tick_ms in range(1, DURATION_MS + 1):
        occupied = OCCUPANCY_START_MS <= tick_ms < OCCUPANCY_END_MS and tick_ms != bounce_ms
        paw1_tripped = case.paw1_trip is not None and case.paw1_trip.active_at(tick_ms)
        mains_lost = case.mains_loss is not None and case.mains_loss.active_at(tick_ms)
        plant.dog_mass_kg = 5.0 if occupied else 0.0
        plant.paw1_tripped = paw1_tripped
        plant.ac_mains_ok = not mains_lost
        relay_was_open = not plant.ksafe1_closed
        previous_speed = plant.belt_speed_mps
        sample = plant.step_1ms()

        # Derive expectations from the scheduled inputs.
        # A PAW1 trip opens both channels and masks the single welded OCC1 contact.
        mismatch = case.occ1_ch1_welded_closed and occupied and not paw1_tripped
        mismatch_ticks = mismatch_ticks + 1 if mismatch else 0
        expect_cross_fault = expect_cross_fault or mismatch_ticks >= CROSS_FAULT_DELAY_MS
        interlock_open = occupied or paw1_tripped or expect_cross_fault
        interlock_ticks = interlock_ticks + 1 if interlock_open else 0
        mains_loss_ticks = mains_loss_ticks + 1 if mains_lost else 0
        require_isolation = (
            ((interlock_open or mains_loss_ticks >= PSU_BROWNOUT_MS) and relay_was_open)
            or interlock_ticks >= relay_deadline_ticks
            or mains_loss_ticks >= PSU_DECAY_MS
        )
        check_isolation = require_isolation or not plant.ksafe1_closed

        belt_not_braking = (
            not math.isfinite(plant.belt_speed_mps)
            or plant.belt_speed_mps < 0.0
            or (plant.belt_speed_mps >= previous_speed if previous_speed > 0.0 else plant.belt_speed_mps != 0.0)
        )

        violation = None
        if plant.ksafe1_cross_fault_latched is not expect_cross_fault:
            violation = "cross_fault_latch"
        elif (require_isolation and plant.ksafe1_closed) or (
            check_isolation and not (0.0 <= plant.dom_act_voltage_v <= residual_limit_v)
        ):
            violation = "actuator_rail_isolation"
        elif check_isolation and (
            plant.wash_power_w != 0 or plant.scraper_power_w != 0 or belt_not_braking
        ):
            violation = "actuator_output_while_isolated"
        elif not interlock_open and not mains_lost and not plant.ksafe1_closed:
            violation = "relay_recovery_on_healthy_inputs"

        if replay or (violation and first_violation is None):
            sample.update(
                occupied=occupied,
                paw1_tripped=paw1_tripped,
                mains_lost=mains_lost,
                expected_cross_fault=expect_cross_fault,
                isolation_required=require_isolation,
                psu_v=round(plant.psu_voltage_v, 2),
                wash_w=plant.wash_power_w,
                scraper_w=plant.scraper_power_w,
            )
        if violation and first_violation is None:
            first_violation = {"check": violation, "sample": dict(sample)}
            if not replay:
                break
        if replay:
            trace.append(sample)

    result: dict[str, Any] = {"case_id": case_id, "inputs": asdict(case), "first_violation": first_violation}
    if replay:
        result["trace_samples"] = trace
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sweep", action="store_true", help="Check every timing case and print a JSON summary.")
    mode.add_argument("--replay", type=int, metavar="CASE_ID", help="Print one case with its full 1 ms trace.")
    args = parser.parse_args(argv)
    if args.replay is not None and not 1 <= args.replay <= len(CASES):
        parser.error(f"--replay case ID must be between 1 and {len(CASES)}")

    thresholds = _load_hil_thresholds(repo_root_from_module())
    relay_deadline_ms, _, residual_limit_v, _ = _validated_d02_thresholds(thresholds)
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "machine_id": "d02",
        "tick_resolution_ms": 1,
        "duration_ms": DURATION_MS,
        "occupancy_start_ms": OCCUPANCY_START_MS,
        "occupancy_end_ms": OCCUPANCY_END_MS,
        "sto_drop_limit_ms": relay_deadline_ms,
        "dom_act_residual_limit_v": residual_limit_v,
    }
    if args.sweep:
        first_failed_case = None
        cases_failed = 0
        for case_id in range(1, len(CASES) + 1):
            result = _run_case(case_id, thresholds)
            if result["first_violation"] is not None:
                cases_failed += 1
                if first_failed_case is None:
                    first_failed_case = result
        report.update(
            cases_tested=len(CASES),
            cases_failed=cases_failed,
            first_failed_case=first_failed_case,
        )
    else:
        result = _run_case(args.replay, thresholds, replay=True)
        cases_failed = int(result["first_violation"] is not None)
        report["case"] = result

    print(json.dumps(report, indent=2, allow_nan=False))
    return 2 if cases_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
