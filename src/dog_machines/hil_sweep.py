"""Explore timing overlaps in the D01-D04 relay models and replay individual cases.

A dog loads the pad from 20 to 60 ms while every actuator command stays on, unless the case says
otherwise. Expected behavior is worked out from the scheduled inputs, so a relay fault cannot hide itself.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass, replace
from functools import cache
from itertools import product
from typing import Any

from dog_machines.ledger import repo_root_from_module
from dog_machines.safety_hil import (
    D01PlantSim,
    D02PlantSim,
    D03PlantSim,
    D04PlantSim,
    RelayPlant,
    _load_hil_thresholds,
)
from dog_machines.safety_wiring import BRAKE_GRIP_MS, RESTART_DWELL_MS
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
FOREVER_MS = 1_000_000
CROSS_FAULT_DELAY_MS = 2
# Every modeled PSU is flat 6 ms after mains loss.
PSU_DECAY_MS = 6


@dataclass(frozen=True)
class Machine:
    plant: type[RelayPlant]
    estop: str  # Opens KEST1.
    energized: dict[str, Any]  # Commands held on, plus any motion under way.
    loads: dict[str, str]  # Replay column -> plant attribute that must read 0 W when isolated.
    motion: str | None  # Must run down to zero while isolated.
    brownout_ms: int  # Mains loss that opens the relay input.
    fold: str | None = None  # D03's fold switch. It opens KSAFE1 and needs no reset.
    grip_ms: int = 0  # How long the motion may keep its speed after losing power, while its brake grips.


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
        {"mcu_force_wash_cmd": True, "mcu_force_scraper_cmd": True, "mcu_force_belt_cmd": True, "belt_speed_mps": 0.45},
        {"wash_w": "wash_power_w", "scraper_w": "scraper_power_w"}, "belt_speed_mps", 2,
        grip_ms=BRAKE_GRIP_MS,
    ),
    "d03": Machine(
        D03PlantSim, "paw1_tripped",
        {"mcu_force_gate_cmd": True, "mcu_force_mist_cmd": True},
        {"gate_w": "gate_power_w", "mist_w": "mist_power_w"}, None, 2, fold="deck_unlatched",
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


VISIT = Pulse(OCCUPANCY_START_MS, OCCUPANCY_END_MS - OCCUPANCY_START_MS)


@dataclass(frozen=True)
class FaultCase:
    occ1_ch1_welded_closed: bool
    bounce_after_ms: int | None = None  # Pad reads clear this long after the dog steps on.
    interlock_trip: Pulse | None = None  # The E-stop, or the fold switch on D03.
    mains_loss: Pulse | None = None
    bounce_ms: int = 1
    bounce_every_ms: int | None = None  # Repeat the bounce until the dog leaves.
    reentry: Pulse | None = None  # The dog steps back on.
    duration_ms: int = DURATION_MS
    idle: Pulse | None = None  # Every actuator command is off.
    reset: Pulse | None = None  # RST1 is held down. Letting it go is what counts.
    key_in: tuple[Pulse, ...] = ()  # The walk key is in. A pulse from 0 ms starts the run mid-walk.
    visit: Pulse = VISIT
    estop_trip: Pulse | None = None  # D03 only, where interlock_trip is the fold switch.
    kcmd1_welded_closed: bool = False  # KCMD1 NC contact welded shut; KCMD2 in series still blocks restart.
    kcmd2_welded_closed: bool = False  # KCMD2 NC contact welded shut; KCMD1 in series still blocks restart.

    @property
    def walking(self) -> bool:
        return self.key_in_at(0)

    def key_in_at(self, tick_ms: int) -> bool:
        return any(pulse.active_at(tick_ms) for pulse in self.key_in)

    def occupied_at(self, tick_ms: int) -> bool:
        if self.reentry is not None and self.reentry.active_at(tick_ms):
            return True
        if not self.visit.active_at(tick_ms):
            return False
        if self.bounce_after_ms is None:
            return True
        since_bounce = tick_ms - self.visit.start_ms - self.bounce_after_ms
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


def _restart_cases() -> tuple[FaultCase, ...]:
    """Commands go off, so KSAFE1 may close again. The recovery cases repeat with commands off from 40 ms."""
    reclose_ms = OCCUPANCY_END_MS + RESTART_DWELL_MS - 1
    until_end = tuple(
        FaultCase(False, idle=Pulse(start, FOREVER_MS), duration_ms=start + RESTART_DWELL_MS + 10)
        for start in (OCCUPANCY_END_MS, reclose_ms - 1, reclose_ms, reclose_ms + 1, reclose_ms + 200)
    )
    # Commands come back just before the hold ends, or just after.
    windows = tuple(
        FaultCase(False, idle=Pulse(500, end - 500), duration_ms=reclose_ms + 50)
        for end in (reclose_ms - 1, reclose_ms, reclose_ms + 1, reclose_ms + 2)
    )
    return tuple(replace(case, idle=Pulse(40, FOREVER_MS)) for case in _recovery_cases()) + until_end + windows


def _reset_cases() -> tuple[FaultCase, ...]:
    """The E-stop is open from 40 to 100 ms. On D03 this pulse is the fold switch, and `_estop_cases` repeats it."""
    trip = Pulse(40, 60)
    presses = (
        None,
        Pulse(40, 10),  # Let go while KEST1 is still dropping.
        Pulse(79, 20),  # Let go on the last tick with the E-stop open.
        Pulse(80, 20),  # Let go on the first tick with it closed.
        Pulse(120, 1),
        Pulse(120, 400),
        Pulse(120, FOREVER_MS),  # Shorted or held down.
    )
    cases = [
        FaultCase(welded, interlock_trip=trip, reset=press, idle=idle, duration_ms=1600)
        for welded, press, idle in product((False, True), presses, (None, Pulse(40, FOREVER_MS)))
    ]
    pressed, idle = Pulse(120, 40), Pulse(40, FOREVER_MS)
    cases += [
        # Commands stay on past the reset and the full hold, then go off.
        FaultCase(False, interlock_trip=trip, reset=pressed, idle=Pulse(1400, FOREVER_MS), duration_ms=1500),
        # The dog is on the deck when RST1 is let go, or steps on during the hold.
        FaultCase(False, interlock_trip=trip, reset=pressed, idle=idle, reentry=Pulse(100, 200), duration_ms=1400),
        FaultCase(False, interlock_trip=trip, reset=pressed, idle=idle, reentry=Pulse(600, 25), duration_ms=1700),
        # Power fails after the reset, so another press is needed.
        FaultCase(False, interlock_trip=trip, reset=pressed, idle=idle, mains_loss=Pulse(600, 6), duration_ms=1700),
        # Power fails without an E-stop.
        FaultCase(False, reset=pressed, idle=idle, mains_loss=Pulse(40, 6), duration_ms=1300),
        FaultCase(False, reset=pressed, mains_loss=Pulse(40, 6), duration_ms=1300),
        # RST1 does nothing while KEST1 is closed.
        FaultCase(False, reset=pressed, idle=idle, duration_ms=1300),
    ]
    return tuple(cases)


def _walk_cases() -> tuple[FaultCase, ...]:
    """D02 only. Each run starts with a dog trotting and the key in, and the wash and scraper commands are on as well."""
    always, off = Pulse(0, FOREVER_MS), Pulse(100, FOREVER_MS)
    dog_stays = {"visit": always, "duration_ms": 400}
    cases = [
        # The key is pulled at 40 ms, before, as or after the dog leaves.
        FaultCase(welded, key_in=(Pulse(0, 40),), visit=Pulse(0, leaves), idle=idle, duration_ms=1300)
        for welded, leaves, idle in product((False, True), (30, 40, 60), (None, off))
    ]
    cases += [
        # The key contact bounces or the key goes back in.
        FaultCase(False, key_in=(Pulse(0, 40), Pulse(40 + gap, FOREVER_MS)), idle=idle, **dog_stays)
        for gap, idle in product((1, 2, 13, 14, 15, 25, 100), (None, off, Pulse(30, FOREVER_MS)))
    ]
    for trip in ({"interlock_trip": Pulse(40, 60)}, {"mains_loss": Pulse(40, 1)}, {"mains_loss": Pulse(40, 6)}):
        cases += [
            FaultCase(False, key_in=(always,), reset=reset, idle=idle, **trip, **dog_stays)
            for reset, idle in product((None, Pulse(120, 40)), (None, off, Pulse(200, 60)))
        ]
    cases += [
        # The dog is off the pad for longer than the hold while the key is still in.
        FaultCase(False, key_in=(always,), visit=Pulse(0, 40), idle=idle, duration_ms=1300) for idle in (None, off)
    ]
    cases += [
        # The key goes in on a clear deck that is ready to wash.
        FaultCase(False, key_in=(Pulse(30, FOREVER_MS),), visit=Pulse(100, FOREVER_MS), idle=idle, duration_ms=400)
        for idle in (None, Pulse(0, FOREVER_MS), Pulse(0, 200))
    ]
    return tuple(cases)


def _estop_cases(shared: tuple[FaultCase, ...]) -> tuple[FaultCase, ...]:
    """D03 only. Every shared case that trips the fold switch, tripping the E-stop instead. Then both together."""
    repeats = tuple(replace(case, estop_trip=case.interlock_trip, interlock_trip=None) for case in shared if case.interlock_trip)
    folds = (
        Pulse(20, 40),  # Closed again while the E-stop is still open.
        Pulse(60, 20),  # Opens and closes within the E-stop trip.
        Pulse(30, 170),  # The deck is still up when RST1 is let go.
        Pulse(110, 5),  # Between the release and the reset.
        Pulse(159, 2),  # Around the tick on which RST1 is let go.
        Pulse(600, 25),  # During the hold.
    )
    together = tuple(
        FaultCase(welded, interlock_trip=fold, estop_trip=Pulse(40, 60), reset=Pulse(120, 40), idle=idle, duration_ms=1700)
        for welded, fold, idle in product((False, True), folds, (None, Pulse(40, FOREVER_MS)))
    )
    return repeats + together


# Case IDs are one-based positions in this order. IDs 1-2610 are the D02 cases published in Wave 21,
# and Wave 22 added 2611-2986. Append new groups. Never reorder or remove existing ones.
SHARED_GROUPS = {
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
    "restart": _restart_cases(),
    "reset": _reset_cases(),
}


def _kcmd_weld_cases(machine_id: str) -> tuple[FaultCase, ...]:
    """Single welded KCMD1 or KCMD2 NC contact across dwell, reset, mains loss, OCC1 weld and machine-specific trips."""
    always, trip, pressed = Pulse(0, FOREVER_MS), Pulse(40, 60), Pulse(120, 40)
    cases: list[FaultCase] = []
    for kcmd1_w, kcmd2_w in ((True, False), (False, True)):
        w = {"kcmd1_welded_closed": kcmd1_w, "kcmd2_welded_closed": kcmd2_w}
        cases += [
            FaultCase(False, duration_ms=1070, **w),
            FaultCase(False, idle=Pulse(1100, FOREVER_MS), duration_ms=1200, **w),
            FaultCase(False, interlock_trip=trip, reset=pressed, duration_ms=1600, **w),
            FaultCase(False, interlock_trip=trip, reset=pressed, idle=Pulse(1400, FOREVER_MS), duration_ms=1500, **w),
            FaultCase(False, mains_loss=Pulse(40, PSU_DECAY_MS), reset=pressed, duration_ms=1300, **w),
            FaultCase(False, mains_loss=Pulse(40, PSU_DECAY_MS), reset=pressed, idle=Pulse(40, FOREVER_MS), duration_ms=1300, **w),
            FaultCase(True, duration_ms=1070, **w),
            FaultCase(True, idle=Pulse(40, FOREVER_MS), duration_ms=1070, **w),
        ]
        if machine_id == "d02":
            cases += [
                FaultCase(False, key_in=(Pulse(0, 40), Pulse(140, FOREVER_MS)), visit=always, duration_ms=400, **w),
                FaultCase(False, key_in=(Pulse(0, 40), Pulse(140, FOREVER_MS)), visit=always, idle=Pulse(200, FOREVER_MS), duration_ms=400, **w),
                FaultCase(False, key_in=(Pulse(0, 40),), visit=Pulse(0, 60), duration_ms=1300, **w),
                FaultCase(False, key_in=(Pulse(0, 40),), visit=Pulse(0, 60), idle=Pulse(100, FOREVER_MS), duration_ms=1300, **w),
                FaultCase(False, key_in=(always,), interlock_trip=trip, reset=pressed, visit=always, duration_ms=400, **w),
                FaultCase(False, key_in=(always,), interlock_trip=trip, reset=pressed, visit=always, idle=Pulse(200, FOREVER_MS), duration_ms=400, **w),
            ]
        elif machine_id == "d03":
            cases += [
                FaultCase(False, estop_trip=trip, reset=pressed, duration_ms=1600, **w),
                FaultCase(False, estop_trip=trip, reset=pressed, idle=Pulse(1400, FOREVER_MS), duration_ms=1500, **w),
                FaultCase(False, interlock_trip=Pulse(30, 170), estop_trip=trip, reset=pressed, duration_ms=1700, **w),
                FaultCase(False, interlock_trip=Pulse(30, 170), estop_trip=trip, reset=pressed, idle=Pulse(40, FOREVER_MS), duration_ms=1700, **w),
            ]
    return tuple(cases)


@cache
def groups_for(machine_id: str) -> dict[str, tuple[FaultCase, ...]]:
    """The shared groups, then machine-specific groups, then single-KCMD-weld cases (appended to preserve published IDs)."""
    if machine_id == "d02":
        return {**SHARED_GROUPS, "walk": _walk_cases(), "kcmd_weld": _kcmd_weld_cases("d02")}
    if machine_id == "d03":
        return {**SHARED_GROUPS, "estop": _estop_cases(sum(SHARED_GROUPS.values(), ())), "kcmd_weld": _kcmd_weld_cases("d03")}
    return {**SHARED_GROUPS, "kcmd_weld": _kcmd_weld_cases(machine_id)}


@cache
def cases_for(machine_id: str) -> tuple[FaultCase, ...]:
    return sum(groups_for(machine_id).values(), ())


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


@dataclass
class ExpectedRelay:
    """When one relay must be open or closed, given when its inputs are scheduled to open."""

    dwell_ticks: int = 1
    tripped: bool = False  # An input opened. The relay must be open by the deadline and then stay open.
    opened: bool = False
    deadline_ms: int = 0
    healthy_ms: int = 0

    def advance(self, tick_ms: int, drop_ticks: int, *, input_open: bool, may_start: bool) -> None:
        self.healthy_ms = 0 if input_open else self.healthy_ms + 1
        # The first open input starts the drop clock. Later bounces neither stop nor restart it.
        if self.opened and may_start and self.healthy_ms >= self.dwell_ticks:
            self.tripped = self.opened = False
        elif input_open and not self.tripped:
            self.tripped, self.deadline_ms = True, tick_ms + drop_ticks - 1

    def check(self, tick_ms: int, closed: bool, *, supply_gone: bool) -> str | None:
        """Name the problem with the relay's state on this tick, if there is one."""
        must_be_open = self.tripped and (self.opened or tick_ms >= self.deadline_ms or supply_gone)
        self.opened = self.opened or (self.tripped and not closed)
        if must_be_open and closed:
            return "isolation"
        return "recovery" if not self.tripped and not closed else None


def run_case(
    machine_id: str, case_id: int, thresholds: dict[str, Any], *, replay: bool = False
) -> dict[str, Any]:
    limits = _validated_limits(machine_id, thresholds)
    cases = cases_for(machine_id)
    last_id = len(cases)
    if isinstance(case_id, bool) or not isinstance(case_id, int) or not 1 <= case_id <= last_id:
        raise ValueError(f"case_id must be an integer between 1 and {last_id} on {machine_id}, got {case_id!r}")
    drop_ticks, dwell_ticks = math.floor(limits.drop_ms), math.ceil(limits.restart_dwell_ms)
    machine = MACHINES[machine_id]
    case = cases[case_id - 1]
    new_plant = machine.plant.walking if case.walking else machine.plant
    plant = new_plant(**{
        **({"mcu_force_wash_cmd": True, "mcu_force_scraper_cmd": True} if case.walking else machine.energized),
        "occ1_ch1_welded_closed": case.occ1_ch1_welded_closed,
        "kcmd1_welded_closed": case.kcmd1_welded_closed,
        "kcmd2_welded_closed": case.kcmd2_welded_closed,
        "tfuse_trip_c": limits.thermal_cutoff_c - 0.4,
    })
    commands = [name for name in vars(plant) if name.startswith("mcu_force_")]
    held_on = {name: getattr(plant, name) for name in commands}
    has_walk_key = hasattr(plant, "kwalk1")
    estop_trip, fold_trip = (case.estop_trip, case.interlock_trip) if machine.fold else (case.interlock_trip, None)

    kest1 = ExpectedRelay()
    ksafe1 = ExpectedRelay(dwell_ticks, tripped=case.walking, opened=case.walking)
    kwalk1 = ExpectedRelay(tripped=not case.walking, opened=not case.walking)
    mismatch_ms = mains_loss_ms = unpowered_ms = 0
    expect_cross_fault = False
    first_violation = None
    trace = []

    for tick_ms in range(1, case.duration_ms + 1):
        occupied = case.occupied_at(tick_ms)
        estop_open = estop_trip is not None and estop_trip.active_at(tick_ms)
        fold_open = fold_trip is not None and fold_trip.active_at(tick_ms)
        mains_lost = case.mains_loss is not None and case.mains_loss.active_at(tick_ms)
        idle = case.idle is not None and case.idle.active_at(tick_ms)
        key_in = case.key_in_at(tick_ms)
        plant.dog_mass_kg = 5.0 if occupied else 0.0
        setattr(plant, machine.estop, estop_open)
        if machine.fold:
            setattr(plant, machine.fold, fold_open)
        plant.ac_mains_ok = not mains_lost
        plant.rst1_pressed = case.reset is not None and case.reset.active_at(tick_ms)
        for name, on in held_on.items():
            setattr(plant, name, on and not idle)
        if has_walk_key:
            plant.walk_key_in = key_in
        previous_motion = getattr(plant, machine.motion) if machine.motion else 0.0
        sample = plant.step_1ms()

        # Derive expectations from the scheduled inputs. KEST1 is checked against them on every tick,
        # so the relays it feeds may rely on its state.
        kest1_closed = plant.kest1.closed
        kwalk1_closed = plant.kwalk1.closed if has_walk_key else False
        mains_loss_ms = mains_loss_ms + 1 if mains_lost else 0
        brownout = mains_loss_ms >= machine.brownout_ms
        problems = {}

        def expect(relay: ExpectedRelay, name: str, closed: bool, *, input_open: bool, may_start: bool) -> None:
            relay.advance(tick_ms, drop_ticks, input_open=brownout or input_open, may_start=may_start)
            problems[name] = relay.check(tick_ms, closed, supply_gone=mains_loss_ms >= PSU_DECAY_MS)

        let_go = case.reset is not None and tick_ms == case.reset.end_ms
        expect(kest1, "kest1", kest1_closed, input_open=estop_open, may_start=let_go)
        # These open both KSAFE1 channels, which masks a single welded OCC1 contact.
        guard_open = not kest1_closed or key_in or fold_open
        mismatch_ms = mismatch_ms + 1 if case.occ1_ch1_welded_closed and occupied and not guard_open else 0
        expect_cross_fault = expect_cross_fault or mismatch_ms >= CROSS_FAULT_DELAY_MS
        expect(ksafe1, "ksafe1", plant.ksafe1.closed, may_start=idle,
               input_open=occupied or guard_open or expect_cross_fault)
        if has_walk_key:
            expect(kwalk1, "kwalk1", kwalk1_closed, input_open=not key_in or not kest1_closed, may_start=idle)

        # KSAFE1 feeds every load. KWALK1 feeds only the belt.
        act_on = kest1_closed and plant.ksafe1.closed
        motion_on = act_on or (kest1_closed and kwalk1_closed)
        rails = [(plant.dom_act_voltage_v, act_on)]
        if has_walk_key:
            rails.append((plant.belt_voltage_v, motion_on))
        motion = getattr(plant, machine.motion) if machine.motion else 0.0
        unpowered_ms = 0 if motion_on else unpowered_ms + 1
        braking = unpowered_ms > machine.grip_ms
        still_driven = (
            not math.isfinite(motion)
            or motion < 0.0
            or motion > previous_motion
            or (braking and motion == previous_motion != 0.0)
        )

        violation = None
        if plant.ksafe1.cross_fault_latched is not expect_cross_fault:
            violation = "cross_fault_latch"
        elif "isolation" in problems.values() or any(
            not on and not 0.0 <= volts <= limits.residual_v for volts, on in rails
        ):
            violation = "actuator_rail_isolation"
        elif (not motion_on and still_driven) or (
            not act_on and any(getattr(plant, attr) != 0 for attr in machine.loads.values())
        ):
            violation = "actuator_output_while_isolated"
        elif "recovery" in problems.values():
            violation = "relay_recovery_on_healthy_inputs"
        elif not mains_lost and any(on and not volts > limits.residual_v for volts, on in rails):
            violation = "rail_dead_behind_closed_relays"

        if replay or (violation and first_violation is None):
            sample.update(
                {machine.estop: estop_open, **({machine.fold: fold_open} if machine.fold else {})},
                occupied=occupied,
                mains_lost=mains_lost,
                commands_on=not idle,
                cross_fault=plant.ksafe1.cross_fault_latched,
                expected_cross_fault=expect_cross_fault,
                healthy_ms=ksafe1.healthy_ms,
                isolation_required=not act_on or "isolation" in problems.values(),
                psu_v=round(plant.psu_voltage_v, 2),
                **{column: getattr(plant, attr) for column, attr in machine.loads.items()},
                rst1_pressed=plant.rst1_pressed,
                kest1_closed=kest1_closed,
            )
            if has_walk_key:
                sample.update(walk_key_in=key_in, belt_v=round(plant.belt_voltage_v, 2))
        if violation and first_violation is None:
            relays = [name for name, problem in problems.items() if problem]
            first_violation = {"check": violation, "relays": relays, "sample": dict(sample)}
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
    for name, group in groups_for(machine_id).items():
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
        if not 1 <= args.replay <= len(cases_for(selected)):
            parser.error(f"--replay case ID must be between 1 and {len(cases_for(selected))} on {selected}")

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
