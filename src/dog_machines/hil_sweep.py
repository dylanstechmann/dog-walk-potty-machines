"""Explore timing overlaps in the D01-D04 KSAFE1 relay models and replay individual cases.

A dog loads the pad from 20 to 60 ms while every actuator command stays on. Expected behavior
is worked out from the scheduled inputs alone, so a relay fault cannot hide itself.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from itertools import product
from typing import Any

from dog_machines.ledger import repo_root_from_module
from dog_machines.safety_hil import (
    D01PlantSim,
    D02PlantSim,
    D03PlantSim,
    D04PlantSim,
    Ksafe1Plant,
    _load_hil_thresholds,
)
from dog_machines.safety_wiring import RESTART_DWELL_MS
from dog_machines.schemas import (
    REQUIRED_STATUS_BOUNDARY,
    SchemaValidationError,
    require_finite_num,
)


SCHEMA = "dog-walk-potty-machines/hil-sweep/1"
OCCUPANCY_START_MS = 20
OCCUPANCY_END_MS = 60
DURATION_MS = 90
PULSE_OFFSETS_MS = (-14, -2, 0, 1, 2, 13, 14)
CROSS_FAULT_DELAY_MS = 2
# Every modeled PSU is flat 6 ms after mains loss.
PSU_DECAY_MS = 6


@dataclass(frozen=True)
class Machine:
    plant: type[Ksafe1Plant]
    interlock: str  # Second series input after OCC1.
    energized: dict[str, Any]  # Commands held on, plus any motion under way.
    loads: dict[str, str]  # Replay column -> plant attribute that must read 0 W when isolated.
    motion: str | None  # Must run down to zero while isolated.
    brownout_ms: int  # Mains loss that opens the relay input.


# D01-D03 trip below 18 V, which their linear PSU decay reaches on the second lost tick.
# D04 treats any mains loss as an open input.
MACHINES = {
    "d01": Machine(
        D01PlantSim, "paw1_tripped",
        {"mcu_force_gate_cmd": True, "mcu_force_wash_cmd": True, "drum_angle_deg": 90.0},
        {"gate_w": "gate_power_w", "wash_w": "wash_power_w"}, "drum_angle_deg", 2,
    ),
    "d02": Machine(
        D02PlantSim, "paw1_tripped",
        {"mcu_force_wash_cmd": True, "mcu_force_belt_cmd": True, "belt_speed_mps": 0.45},
        {"wash_w": "wash_power_w", "scraper_w": "scraper_power_w"}, "belt_speed_mps", 2,
    ),
    "d03": Machine(
        D03PlantSim, "deck_unlatched",
        {"mcu_force_gate_cmd": True, "mcu_force_mist_cmd": True},
        {"gate_w": "gate_power_w", "mist_w": "mist_power_w"}, None, 2,
    ),
    "d04": Machine(
        D04PlantSim, "port1_tripped",
        {"mcu_force_gate_cmd": True, "mcu_force_wash_cmd": True, "drum_angle_deg": 90.0},
        {"gate_w": "gate_power_w", "wash_w": "wash_power_w"}, "drum_angle_deg", 1,
    ),
}


@dataclass(frozen=True)
class Pulse:
    start_ms: int
    duration_ms: int

    @property
    def end_ms(self) -> int:
        return self.start_ms + self.duration_ms

    def active_at(self, tick_ms: int) -> bool:
        return self.start_ms <= tick_ms < self.end_ms


@dataclass(frozen=True)
class FaultCase:
    occ1_ch1_welded_closed: bool
    bounce_after_ms: int | None = None  # Pad reads clear this long after the dog steps on.
    interlock_trip: Pulse | None = None  # PAW1, STOW1 or PORT1.
    mains_loss: Pulse | None = None
    bounce_ms: int = 1
    bounce_every_ms: int | None = None  # Repeat the bounce until the dog leaves.
    reentry: Pulse | None = None  # The dog steps back on.
    duration_ms: int = DURATION_MS

    def occupied_at(self, tick_ms: int) -> bool:
        if self.reentry is not None and self.reentry.active_at(tick_ms):
            return True
        if not OCCUPANCY_START_MS <= tick_ms < OCCUPANCY_END_MS:
            return False
        if self.bounce_after_ms is None:
            return True
        since_bounce = tick_ms - OCCUPANCY_START_MS - self.bounce_after_ms
        if self.bounce_every_ms is not None and since_bounce >= 0:
            since_bounce %= self.bounce_every_ms
        return not 0 <= since_bounce < self.bounce_ms


def _pulses(*durations_ms: int) -> tuple[Pulse | None, ...]:
    return (None,) + tuple(
        Pulse(OCCUPANCY_START_MS + offset, duration)
        for offset, duration in product(PULSE_OFFSETS_MS, durations_ms)
    )


def _recovery_cases() -> tuple[FaultCase, ...]:
    """Run past the restart dwell, with each input reopening before, on and after the re-close tick."""
    def full_run(case: dict[str, Any]) -> FaultCase:
        ends = [p.end_ms for p in case.values() if isinstance(p, Pulse)]
        return FaultCase(**case, duration_ms=max([OCCUPANCY_END_MS, *ends]) + RESTART_DWELL_MS + 10)

    reclose_ms = OCCUPANCY_END_MS + RESTART_DWELL_MS - 1
    cases: list[dict[str, Any]] = [
        {"occ1_ch1_welded_closed": False},
        {"occ1_ch1_welded_closed": True},
        # The second interlock is held 40 ms longer than the dog stays.
        {"occ1_ch1_welded_closed": False, "interlock_trip": Pulse(40, 60)},
        {"occ1_ch1_welded_closed": False, "bounce_after_ms": 1, "bounce_every_ms": 15},
        # Chatter this fast never holds a mismatch for 2 ms, so the weld shows up on the next visit.
        {"occ1_ch1_welded_closed": True, "bounce_after_ms": 1, "bounce_every_ms": 2},
        {"occ1_ch1_welded_closed": True, "bounce_after_ms": 1, "bounce_every_ms": 2,
         "reentry": Pulse(reclose_ms + 40, 40)},
    ]
    starts = (OCCUPANCY_END_MS + 1, OCCUPANCY_END_MS + RESTART_DWELL_MS // 2,
              reclose_ms - 1, reclose_ms, reclose_ms + 1)
    for name, durations in (("reentry", (1, 25)), ("interlock_trip", (1, 25)), ("mains_loss", (1, PSU_DECAY_MS))):
        cases.extend(
            {"occ1_ch1_welded_closed": False, name: Pulse(start, duration)}
            for start, duration in product(starts, durations)
        )
    return tuple(map(full_run, cases))


# Case IDs are one-based positions in this order. IDs 1-2610 are the D02 cases published in Wave 21.
# Append new groups. Never reorder or remove existing ones.
CASE_GROUPS = {
    "overlap": tuple(
        FaultCase(*inputs)
        for inputs in product((False, True), (None, 1, 2), _pulses(1, 2, 14, 25), _pulses(1, PSU_DECAY_MS))
    ),
    "late_bounce": tuple(
        FaultCase(welded, after, bounce_ms=width)
        for welded, width in product((False, True), (1, 2, 14, 25))
        for after in range(3, OCCUPANCY_END_MS - OCCUPANCY_START_MS - width + 1)
    ),
    "chatter": tuple(
        FaultCase(welded, after, bounce_ms=width, bounce_every_ms=every)
        for welded, after, every, width in product(
            (False, True), (1, 13, 14), (2, 3, 5, 10, 14, 15, 16, 20), (1, 2, 5)
        )
        if width < every
    ),
    "recovery": _recovery_cases(),
}
CASES = tuple(case for group in CASE_GROUPS.values() for case in group)


@dataclass(frozen=True)
class Limits:
    drop_ms: float
    residual_v: float
    thermal_cutoff_c: float
    restart_dwell_ms: float


def _validated_limits(machine_id: str, thresholds: dict[str, Any]) -> Limits:
    if machine_id not in MACHINES:
        raise ValueError(f"machine_id must be one of {', '.join(MACHINES)}, got {machine_id!r}")

    def limit(name: str) -> float:
        return require_finite_num(thresholds[f"{machine_id}_{name}"], f"{machine_id}_{name}")

    limits = Limits(limit("sto_drop_limit_ms"), limit("dom_act_residual_max_v"),
                    limit("thermal_cutoff_c"), limit("restart_dwell_ms"))
    max_window_ms = OCCUPANCY_END_MS - OCCUPANCY_START_MS
    if not 1 <= math.floor(limits.drop_ms) <= max_window_ms:
        raise SchemaValidationError(
            f"{machine_id}_sto_drop_limit_ms must fall within [1, {max_window_ms}] ms, got {limits.drop_ms!r}"
        )
    if limits.residual_v < 0.0:
        raise SchemaValidationError(
            f"{machine_id}_dom_act_residual_max_v must be >= 0 V, got {limits.residual_v!r}"
        )
    if limits.thermal_cutoff_c <= 0.0:
        raise SchemaValidationError(f"{machine_id}_thermal_cutoff_c must be > 0 C, got {limits.thermal_cutoff_c!r}")
    if not limits.drop_ms < limits.restart_dwell_ms <= RESTART_DWELL_MS:
        raise SchemaValidationError(
            f"{machine_id}_restart_dwell_ms must exceed the drop limit and stay within the "
            f"{RESTART_DWELL_MS} ms the recovery cases cover, got {limits.restart_dwell_ms!r}"
        )
    return limits


def run_case(
    machine_id: str, case_id: int, thresholds: dict[str, Any], *, replay: bool = False
) -> dict[str, Any]:
    if isinstance(case_id, bool) or not isinstance(case_id, int) or not 1 <= case_id <= len(CASES):
        raise ValueError(f"case_id must be an integer between 1 and {len(CASES)}, got {case_id!r}")
    limits = _validated_limits(machine_id, thresholds)
    drop_ticks, dwell_ticks = math.floor(limits.drop_ms), math.ceil(limits.restart_dwell_ms)
    machine = MACHINES[machine_id]
    case = CASES[case_id - 1]
    plant = machine.plant(
        occ1_ch1_welded_closed=case.occ1_ch1_welded_closed,
        tfuse_trip_c=limits.thermal_cutoff_c - 0.4,
        **machine.energized,
    )
    mismatch_ms = mains_loss_ms = healthy_ms = deadline_ms = 0
    expect_cross_fault = tripped = opened = False
    first_violation = None
    trace = []

    for tick_ms in range(1, case.duration_ms + 1):
        occupied = case.occupied_at(tick_ms)
        interlock_open = case.interlock_trip is not None and case.interlock_trip.active_at(tick_ms)
        mains_lost = case.mains_loss is not None and case.mains_loss.active_at(tick_ms)
        plant.dog_mass_kg = 5.0 if occupied else 0.0
        setattr(plant, machine.interlock, interlock_open)
        plant.ac_mains_ok = not mains_lost
        previous_motion = getattr(plant, machine.motion) if machine.motion else 0.0
        sample = plant.step_1ms()

        # Derive expectations from the scheduled inputs.
        # The second interlock opens both channels and masks the single welded OCC1 contact.
        mismatch = case.occ1_ch1_welded_closed and occupied and not interlock_open
        mismatch_ms = mismatch_ms + 1 if mismatch else 0
        expect_cross_fault = expect_cross_fault or mismatch_ms >= CROSS_FAULT_DELAY_MS
        mains_loss_ms = mains_loss_ms + 1 if mains_lost else 0
        input_open = (
            occupied or interlock_open or expect_cross_fault or mains_loss_ms >= machine.brownout_ms
        )
        healthy_ms = 0 if input_open else healthy_ms + 1
        if tripped and healthy_ms >= dwell_ticks:
            tripped = opened = False
        elif input_open and not tripped:
            tripped, deadline_ms = True, tick_ms + drop_ticks - 1
        # The first open input starts the drop clock. Later bounces neither stop nor restart it.
        require_isolation = tripped and (
            opened or tick_ms >= deadline_ms or mains_loss_ms >= PSU_DECAY_MS
        )
        relay_open = not plant.ksafe1_closed
        opened = opened or (tripped and relay_open)
        check_isolation = require_isolation or relay_open

        motion = getattr(plant, machine.motion) if machine.motion else 0.0
        still_driven = (
            not math.isfinite(motion)
            or motion < 0.0
            or (motion >= previous_motion if previous_motion > 0.0 else motion != 0.0)
        )

        violation = None
        if plant.ksafe1_cross_fault_latched is not expect_cross_fault:
            violation = "cross_fault_latch"
        elif (require_isolation and not relay_open) or (
            check_isolation and not (0.0 <= plant.dom_act_voltage_v <= limits.residual_v)
        ):
            violation = "actuator_rail_isolation"
        elif check_isolation and (
            still_driven or any(getattr(plant, attr) != 0 for attr in machine.loads.values())
        ):
            violation = "actuator_output_while_isolated"
        elif relay_open and not tripped:
            violation = "relay_recovery_on_healthy_inputs"

        if replay or (violation and first_violation is None):
            sample.update(
                {machine.interlock: interlock_open},
                occupied=occupied,
                mains_lost=mains_lost,
                cross_fault=plant.ksafe1_cross_fault_latched,
                expected_cross_fault=expect_cross_fault,
                healthy_ms=healthy_ms,
                isolation_required=require_isolation,
                psu_v=round(plant.psu_voltage_v, 2),
                **{column: getattr(plant, attr) for column, attr in machine.loads.items()},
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


def _limits_report(machine_id: str, thresholds: dict[str, Any]) -> dict[str, Any]:
    limits = _validated_limits(machine_id, thresholds)
    return {
        "machine_id": machine_id,
        "sto_drop_limit_ms": limits.drop_ms,
        "restart_dwell_ms": limits.restart_dwell_ms,
        "dom_act_residual_limit_v": limits.residual_v,
    }


def sweep_machine(machine_id: str, thresholds: dict[str, Any]) -> dict[str, Any]:
    report = _limits_report(machine_id, thresholds)
    groups: dict[str, dict[str, int]] = {}
    first_failed_case = None
    case_id = 0
    for name, group in CASE_GROUPS.items():
        groups[name] = {"first_case_id": case_id + 1, "cases_tested": len(group), "cases_failed": 0}
        for _ in group:
            case_id += 1
            result = run_case(machine_id, case_id, thresholds)
            if result["first_violation"] is not None:
                groups[name]["cases_failed"] += 1
                first_failed_case = first_failed_case or result
    report.update(
        cases_tested=case_id,
        cases_failed=sum(group["cases_failed"] for group in groups.values()),
        case_groups=groups,
        first_failed_case=first_failed_case,
    )
    return report


def main(argv: list[str] | None = None, *, machine_id: str | None = None) -> int:
    """Run the CLI. A fixed machine_id drops the --machine option."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sweep", action="store_true", help="Check every timing case and print a JSON summary.")
    mode.add_argument("--replay", type=int, metavar="CASE_ID", help="Print one case with its full 1 ms trace.")
    if machine_id is None:
        parser.add_argument("--machine", choices=(*MACHINES, "all"), default="all",
                            help="Machine to check. A replay needs one machine (default: all).")
    args = parser.parse_args(argv)
    selected = machine_id or args.machine
    if args.replay is not None:
        if selected == "all":
            parser.error("--replay needs --machine d01, d02, d03 or d04")
        if not 1 <= args.replay <= len(CASES):
            parser.error(f"--replay case ID must be between 1 and {len(CASES)}")

    thresholds = _load_hil_thresholds(repo_root_from_module())
    report: dict[str, Any] = {
        "schema": SCHEMA,
        "status_boundary": dict(REQUIRED_STATUS_BOUNDARY),
        "hardware_status": "unmeasured",
        "bench_measurements": [],
        "tick_resolution_ms": 1,
        "occupancy_start_ms": OCCUPANCY_START_MS,
        "occupancy_end_ms": OCCUPANCY_END_MS,
    }
    if args.replay is not None:
        result = run_case(selected, args.replay, thresholds, replay=True)
        cases_failed = int(result["first_violation"] is not None)
        report.update(_limits_report(selected, thresholds), case=result)
    elif selected == "all":
        machines = [sweep_machine(mid, thresholds) for mid in MACHINES]
        cases_failed = sum(m["cases_failed"] for m in machines)
        report.update(
            cases_tested=sum(m["cases_tested"] for m in machines),
            cases_failed=cases_failed,
            machines=machines,
        )
    else:
        report.update(sweep_machine(selected, thresholds))
        cases_failed = report["cases_failed"]

    print(json.dumps(report, indent=2, allow_nan=False))
    return 2 if cases_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
